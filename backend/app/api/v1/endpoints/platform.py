"""
Platform console API — for the SOJIP company's own operators.

This is the ONE place that deliberately crosses tenant boundaries, so it
is deliberately narrow:

  * It exposes who each institution is, what they pay for, and how big
    they are (users, projects, dates) — NOT what their students wrote.
    There is no endpoint here that returns a project, canvas, or note.
  * Every mutation is a named, single-purpose operation (provision,
    suspend, change plan, issue reset link) — there is no generic
    "edit any row" endpoint. "Managing the central database" means
    these operations; raw database access stays with ops tooling
    (psql, backups, migrations), not a web UI.
  * Access is checked from the database on every request
    (`require_platform_admin`), never from a claim inside the token.
"""
from collections import defaultdict
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies.platform import require_platform_admin
from app.core.database import get_db
from app.models.audit_event import SCOPE_PLATFORM, AuditEvent
from app.models.plan import STATUS_ACTIVE, STATUS_TRIALING, Plan, Subscription
from app.models.project import Project
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.audit import AuditEventRead
from app.schemas.platform import (
    PlanChange,
    PlatformUserRead,
    ResetLinkResponse,
    TenantCreate,
    TenantOverview,
    TenantUpdate,
)
from app.services.account_deletion import delete_institution, finish_erasure
from app.services.audit_service import record_audit
from app.services.password_reset import RESET_TOKEN_TTL, issue_reset_link
from app.services.tenant_admin_service import provision_tenant, set_tenant_plan

router = APIRouter()

_LIVE_SUBSCRIPTION_STATUSES = (STATUS_ACTIVE, STATUS_TRIALING)


async def _overviews(db: AsyncSession, tenants: list[Tenant]) -> list[TenantOverview]:
    """Build the overview rows with a handful of grouped queries — one per
    metric across all tenants, not a query per tenant."""
    if not tenants:
        return []
    ids = [t.id for t in tenants]

    user_counts = dict((await db.execute(
        select(User.tenant_id, func.count()).where(User.tenant_id.in_(ids))
        .group_by(User.tenant_id)
    )).all())
    project_counts = dict((await db.execute(
        select(Project.tenant_id, func.count()).where(Project.tenant_id.in_(ids))
        .group_by(Project.tenant_id)
    )).all())

    admins: dict[UUID, list[str]] = defaultdict(list)
    for tenant_id, email in (await db.execute(
        select(User.tenant_id, User.email)
        .where(User.tenant_id.in_(ids), User.role == "admin", User.is_active.is_(True))
        .order_by(User.created_at.asc())
    )).all():
        admins[tenant_id].append(email)

    # Newest live subscription per tenant.
    latest: dict[UUID, tuple[Subscription, Plan]] = {}
    for sub, plan in (await db.execute(
        select(Subscription, Plan)
        .join(Plan, Plan.id == Subscription.plan_id)
        .where(
            Subscription.tenant_id.in_(ids),
            Subscription.status.in_(_LIVE_SUBSCRIPTION_STATUSES),
        )
        .order_by(Subscription.created_at.desc())
    )).all():
        latest.setdefault(sub.tenant_id, (sub, plan))

    out = []
    for t in tenants:
        sub, plan = latest.get(t.id, (None, None))
        out.append(TenantOverview(
            id=t.id, name=t.name, slug=t.slug, is_active=t.is_active,
            registration_mode=t.registration_mode, registered_at=t.created_at,
            user_count=user_counts.get(t.id, 0), project_count=project_counts.get(t.id, 0),
            admin_emails=admins.get(t.id, []),
            plan_slug=plan.slug if plan else None,
            plan_name=plan.name if plan else None,
            plan_interval=plan.billing_interval if plan and not plan.is_free else None,
            subscription_status=sub.status if sub else None,
            subscription_started_at=sub.created_at if sub else None,
            current_period_end=sub.current_period_end if sub else None,
        ))
    return out


async def _tenant_or_404(db: AsyncSession, tenant_id: UUID) -> Tenant:
    tenant = (await db.execute(select(Tenant).where(Tenant.id == tenant_id))).scalar_one_or_none()
    if tenant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Institution not found")
    return tenant


async def _overview_of(db: AsyncSession, tenant: Tenant) -> TenantOverview:
    return (await _overviews(db, [tenant]))[0]


async def _audit(
    db: AsyncSession, actor: User, action: str, tenant: Tenant, *,
    target_type: str = "tenant", target_id: UUID | None = None,
    target_label: str | None = None, detail: dict | None = None,
):
    await record_audit(
        db, actor=actor, scope=SCOPE_PLATFORM, action=action, tenant_id=tenant.id,
        target_type=target_type, target_id=target_id or tenant.id,
        target_label=target_label if target_label is not None else tenant.name, detail=detail,
    )


@router.get("/tenants", response_model=list[TenantOverview])
async def list_tenants(
    _actor: User = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db),
):
    """Every institution: plan, size, registration date, status."""
    tenants = (await db.execute(select(Tenant).order_by(Tenant.created_at.asc()))).scalars().all()
    return await _overviews(db, list(tenants))


@router.post("/tenants", response_model=TenantOverview, status_code=status.HTTP_201_CREATED)
async def create_tenant(
    payload: TenantCreate,
    actor: User = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db),
):
    """Provision a new institution: its isolated space, its first admin,
    and its subscription, in one step. The admin can sign in immediately
    (Institution = the slug) and start creating their own people."""
    tenant = await provision_tenant(
        db, name=payload.name, slug=payload.slug,
        admin_email=str(payload.admin_email), admin_full_name=payload.admin_full_name,
        admin_password=payload.admin_password, plan_slug=payload.plan_slug,
        registration_mode=payload.registration_mode,
    )
    await _audit(db, actor, "tenant.created", tenant, detail={
        "slug": tenant.slug, "plan": payload.plan_slug,
        "registration_mode": payload.registration_mode,
        "first_admin": str(payload.admin_email),
    })
    return await _overview_of(db, tenant)


@router.patch("/tenants/{tenant_id}", response_model=TenantOverview)
async def update_tenant(
    tenant_id: UUID,
    payload: TenantUpdate,
    actor: User = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db),
):
    tenant = await _tenant_or_404(db, tenant_id)
    changes: dict[str, dict[str, str]] = {}
    if payload.name is not None and payload.name != tenant.name:
        changes["name"] = {"from": tenant.name, "to": payload.name}
        tenant.name = payload.name
    if (
        payload.registration_mode is not None
        and payload.registration_mode != tenant.registration_mode
    ):
        changes["registration_mode"] = {
            "from": tenant.registration_mode, "to": payload.registration_mode,
        }
        tenant.registration_mode = payload.registration_mode
    await db.flush()
    if changes:
        await _audit(db, actor, "tenant.updated", tenant, detail={"changes": changes})
    return await _overview_of(db, tenant)


async def _set_active(
    db: AsyncSession, actor: User, tenant_id: UUID, active: bool
) -> TenantOverview:
    tenant = await _tenant_or_404(db, tenant_id)
    if not active and tenant.id == actor.tenant_id:
        # Suspending your own tenant would lock every platform operator
        # out of the console with no way back in except the database.
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You can't suspend the institution your own account belongs to",
        )
    changed = tenant.is_active != active
    tenant.is_active = active
    await db.flush()
    if changed:
        await _audit(db, actor, "tenant.reactivated" if active else "tenant.suspended", tenant)
    return await _overview_of(db, tenant)


@router.post("/tenants/{tenant_id}/suspend", response_model=TenantOverview)
async def suspend_tenant(
    tenant_id: UUID,
    actor: User = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db),
):
    """Cut an institution off. Takes effect on the very next request from
    any of its users — not when their tokens expire. Nothing is deleted."""
    return await _set_active(db, actor, tenant_id, False)


@router.post("/tenants/{tenant_id}/reactivate", response_model=TenantOverview)
async def reactivate_tenant(
    tenant_id: UUID,
    actor: User = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db),
):
    return await _set_active(db, actor, tenant_id, True)


@router.put("/tenants/{tenant_id}/plan", response_model=TenantOverview)
async def change_tenant_plan(
    tenant_id: UUID,
    payload: PlanChange,
    actor: User = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db),
):
    """Move an institution to another plan (any weekly/monthly/annual
    variant). History is kept — the old subscription is marked canceled."""
    tenant = await _tenant_or_404(db, tenant_id)
    before = await _overview_of(db, tenant)
    await set_tenant_plan(db, tenant.id, payload.plan_slug, note=payload.note)
    after = await _overview_of(db, tenant)
    if before.plan_slug != after.plan_slug:
        await _audit(db, actor, "tenant.plan_changed", tenant, detail={
            "from": before.plan_slug, "to": after.plan_slug, "note": payload.note,
        })
    return after


@router.get("/tenants/{tenant_id}/users", response_model=list[PlatformUserRead])
async def list_tenant_users(
    tenant_id: UUID,
    _actor: User = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db),
):
    """For support: who has an account in this institution, in what role."""
    await _tenant_or_404(db, tenant_id)
    users = (await db.execute(
        select(User).where(User.tenant_id == tenant_id).order_by(User.role, User.full_name)
    )).scalars().all()
    return [
        PlatformUserRead(
            id=u.id, email=u.email, full_name=u.full_name, role=u.role,
            skill_tier=u.skill_tier, is_active=u.is_active,
            is_platform_admin=u.is_platform_admin, registered_at=u.created_at,
        )
        for u in users
    ]


@router.post("/tenants/{tenant_id}/users/{user_id}/reset-link", response_model=ResetLinkResponse)
async def issue_user_reset_link(
    tenant_id: UUID,
    user_id: UUID,
    actor: User = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db),
):
    """Recover a locked-out account (typically an institution's admin).
    With no email provider wired in yet, the operator relays the link."""
    tenant = await _tenant_or_404(db, tenant_id)
    user = (await db.execute(
        select(User).where(User.id == user_id, User.tenant_id == tenant_id)
    )).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    link = await issue_reset_link(db, user)
    # Records THAT a link was issued and for whom — never the link itself.
    await _audit(db, actor, "user.reset_link_issued", tenant,
                 target_type="user", target_id=user.id, target_label=user.email)
    return ResetLinkResponse(
        reset_link=link, expires_in_minutes=int(RESET_TOKEN_TTL.total_seconds() // 60)
    )


@router.get("/audit", response_model=list[AuditEventRead])
async def platform_audit_log(
    tenant_id: UUID | None = None,
    limit: int = Query(50, ge=1, le=200),
    before: datetime | None = None,
    _actor: User = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db),
):
    """Who did what, newest first — across every institution, or one
    (`tenant_id`). Page backwards with `before` (an event's created_at)."""
    stmt = (
        select(AuditEvent, Tenant.name)
        .outerjoin(Tenant, Tenant.id == AuditEvent.tenant_id)
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
        .limit(limit)
    )
    if tenant_id is not None:
        stmt = stmt.where(AuditEvent.tenant_id == tenant_id)
    if before is not None:
        stmt = stmt.where(AuditEvent.created_at < before)
    return [
        AuditEventRead(
            id=e.id, created_at=e.created_at, scope=e.scope, actor=e.actor_email,
            action=e.action, target_type=e.target_type, target_id=e.target_id,
            target_label=e.target_label, tenant_id=e.tenant_id, tenant_name=name,
            detail=e.detail,
        )
        for e, name in (await db.execute(stmt)).all()
    ]


class DeleteTenantRequest(BaseModel):
    confirm_slug: str


@router.delete("/tenants/{tenant_id}")
async def delete_tenant(
    tenant_id: UUID,
    payload: DeleteTenantRequest,
    background_tasks: BackgroundTasks,
    actor: User = Depends(require_platform_admin),
    db: AsyncSession = Depends(get_db),
):
    """Close an institution and erase EVERYTHING it owns: people, projects,
    reviews, scores, its subscription history. Irreversible.

    Three deliberate hurdles, because this is the most destructive action in
    the product: the institution must already be suspended, it can't be your
    own, and you must type its sign-in code. What survives is the audit
    record that it happened (name, code, how many people) — no personal data.
    """
    tenant = await _tenant_or_404(db, tenant_id)
    if tenant.id == actor.tenant_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You can't delete the institution your own account belongs to",
        )
    if tenant.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Suspend the institution first. Deleting an active institution is refused.",
        )
    if payload.confirm_slug != tenant.slug:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The sign-in code you typed doesn't match this institution.",
        )
    people = (await db.execute(
        select(func.count()).select_from(User).where(User.tenant_id == tenant.id)
    )).scalar_one()
    projects = (await db.execute(
        select(func.count()).select_from(Project).where(Project.tenant_id == tenant.id)
    )).scalar_one()
    # Recorded BEFORE the delete; the tenant link on the event is then nulled
    # by the database, and the name/code/counts in `detail` are what remain.
    await _audit(db, actor, "tenant.deleted", tenant,
                 detail={"slug": tenant.slug, "people": people, "projects": projects})
    leftovers, _ = await delete_institution(db, tenant.id)
    background_tasks.add_task(finish_erasure, leftovers)
    return {"deleted": True, "people": people, "projects": projects}
