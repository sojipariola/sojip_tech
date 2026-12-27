"""
An institution's own user management — for its admin, about its own people.

Everything here is scoped to the caller's tenant (`ctx.tenant_id` from the
JWT). There is no way to name another tenant, so nothing here can reach
across institutions; the platform console (/platform) is the only place
that does, and it says so.
"""
from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_current_user, get_tenant_context, get_tenant_db
from app.core.security import hash_password
from app.core.sign_in_mode import refuse_local_accounts, refuse_role_change
from app.core.tenant_context import TenantContext
from app.models.audit_event import SCOPE_INSTITUTION, SCOPE_PLATFORM, AuditEvent
from app.models.tenant import REGISTRATION_MODES, Tenant
from app.models.user import User
from app.schemas.admin import (
    AdminUserCreate,
    AdminUserRead,
    AdminUserUpdate,
    TenantSettingsRead,
    TenantSettingsUpdate,
)
from app.schemas.audit import AuditEventRead
from app.schemas.platform import ResetLinkResponse
from app.services.account_deletion import delete_person, ensure_can_delete, finish_erasure
from app.services.audit_service import record_audit
from app.services.email_change import email_is_taken, retire_outstanding_tokens
from app.services.password_reset import RESET_TOKEN_TTL, issue_reset_link
from app.services.tenant_admin_service import apply_user_update, validate_role_and_tier

router = APIRouter()


def _require_admin(ctx: TenantContext) -> None:
    if ctx.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an institution administrator can manage users",
        )


async def _audit(db: AsyncSession, ctx: TenantContext, actor: User, action: str, target: User,
                 detail: dict | None = None):
    await record_audit(
        db, actor=actor, scope=SCOPE_INSTITUTION, action=action, tenant_id=ctx.tenant_id,
        target_type="user", target_id=target.id, target_label=target.email, detail=detail,
    )


def _read(u: User) -> AdminUserRead:
    return AdminUserRead(
        id=u.id, email=u.email, full_name=u.full_name, role=u.role,
        skill_tier=u.skill_tier, is_active=u.is_active, registered_at=u.created_at,
    )


async def _user_in_tenant(db: AsyncSession, ctx: TenantContext, user_id: UUID) -> User:
    """404 (not 403) for anyone outside the tenant, so ids from other
    institutions can't even be confirmed to exist."""
    user = (await db.execute(
        select(User).where(User.id == user_id, User.tenant_id == ctx.tenant_id)
    )).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return user


@router.get("/users", response_model=list[AdminUserRead])
async def list_users(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Everyone in this institution, including deactivated accounts."""
    _require_admin(ctx)
    users = (await db.execute(
        select(User).where(User.tenant_id == ctx.tenant_id).order_by(User.role, User.full_name)
    )).scalars().all()
    return [_read(u) for u in users]


@router.post("/users", response_model=AdminUserRead, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: AdminUserCreate,
    ctx: TenantContext = Depends(get_tenant_context),
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Create an account in this institution, in any role — this is how
    teachers and other admins come to exist (they can't self-register)."""
    _require_admin(ctx)
    refuse_local_accounts()  # with Skillpath sign-in, accounts are created there
    validate_role_and_tier(payload.role, payload.skill_tier)

    exists = (await db.execute(
        select(User.id).where(User.tenant_id == ctx.tenant_id, User.email == str(payload.email))
    )).first()
    if exists is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered in this institution",
        )

    user = User(
        tenant_id=ctx.tenant_id, email=str(payload.email), full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=payload.role, skill_tier=payload.skill_tier,
    )
    db.add(user)
    await db.flush()
    await _audit(db, ctx, actor, "user.created", user,
                 {"role": user.role, "skill_tier": user.skill_tier})
    return _read(user)


@router.patch("/users/{user_id}", response_model=AdminUserRead)
async def update_user(
    user_id: UUID,
    payload: AdminUserUpdate,
    ctx: TenantContext = Depends(get_tenant_context),
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Change someone's role or skill tier, or deactivate/reactivate them.
    A deactivated user is locked out on their very next request."""
    _require_admin(ctx)
    target = await _user_in_tenant(db, ctx, user_id)
    if payload.role is not None and payload.role != target.role:
        refuse_role_change()
    if payload.email is not None and str(payload.email).strip() != target.email:
        refuse_local_accounts()
    before = {"role": target.role, "skill_tier": target.skill_tier, "is_active": target.is_active}
    await apply_user_update(
        db, actor=actor, target=target,
        role=payload.role, skill_tier=payload.skill_tier, is_active=payload.is_active,
    )
    after = {"role": target.role, "skill_tier": target.skill_tier, "is_active": target.is_active}
    changes = {k: {"from": before[k], "to": after[k]} for k in before if before[k] != after[k]}
    if changes:  # a request that changed nothing isn't an event
        await _audit(db, ctx, actor, "user.updated", target, {"changes": changes})

    # Correcting details. (apply_user_update above already refused if `actor`
    # may not touch this person.) The audit event lists WHICH fields, never the values.
    edited: list[str] = []
    if payload.full_name is not None:
        name = " ".join(payload.full_name.split())
        if len(name) < 2:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Please enter a name."
            )
        if name != target.full_name:
            target.full_name = name
            edited.append("full_name")
    if payload.email is not None and str(payload.email).strip() != target.email:
        new_email = str(payload.email).strip()
        if await email_is_taken(db, ctx.tenant_id, new_email, excluding_user_id=target.id):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Another account in this institution already uses that email.",
            )
        target.email = new_email
        await retire_outstanding_tokens(db, target.id)   # links sent to the old address must die
        edited.append("email")
    if edited:
        await db.flush()
        await _audit(db, ctx, actor, "user.profile_edited", target, {"fields": edited})
    return _read(target)


@router.post("/users/{user_id}/reset-link", response_model=ResetLinkResponse)
async def issue_reset_link_for_user(
    user_id: UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Help someone who's locked out. With no email provider wired in yet,
    the admin relays the link (single-use, expires in an hour)."""
    _require_admin(ctx)
    refuse_local_accounts()
    target = await _user_in_tenant(db, ctx, user_id)
    if target.is_platform_admin and not actor.is_platform_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a platform administrator can reset a platform administrator's password",
        )
    link = await issue_reset_link(db, target)
    await _audit(db, ctx, actor, "user.reset_link_issued", target)
    return ResetLinkResponse(
        reset_link=link, expires_in_minutes=int(RESET_TOKEN_TTL.total_seconds() // 60)
    )


async def _own_tenant(db: AsyncSession, ctx: TenantContext) -> Tenant:
    return (await db.execute(select(Tenant).where(Tenant.id == ctx.tenant_id))).scalar_one()


@router.get("/settings", response_model=TenantSettingsRead)
async def get_settings(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    _require_admin(ctx)
    t = await _own_tenant(db, ctx)
    return TenantSettingsRead(name=t.name, slug=t.slug, registration_mode=t.registration_mode)


@router.patch("/settings", response_model=TenantSettingsRead)
async def update_settings(
    payload: TenantSettingsUpdate,
    ctx: TenantContext = Depends(get_tenant_context),
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Choose how people join: open self-registration, or invite-only
    (accounts created by an admin)."""
    _require_admin(ctx)
    t = await _own_tenant(db, ctx)
    if payload.registration_mode is not None:
        if payload.registration_mode not in REGISTRATION_MODES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Invalid registration_mode. Must be one of: "
                    + ", ".join(REGISTRATION_MODES)
                ),
            )
        if payload.registration_mode != t.registration_mode:
            old = t.registration_mode
            t.registration_mode = payload.registration_mode
            await db.flush()
            await record_audit(
                db, actor=actor, scope=SCOPE_INSTITUTION, action="settings.updated",
                tenant_id=t.id, target_type="settings", target_id=t.id, target_label=t.name,
                detail={"changes": {"registration_mode": {"from": old, "to": t.registration_mode}}},
            )
    await db.flush()
    return TenantSettingsRead(name=t.name, slug=t.slug, registration_mode=t.registration_mode)


@router.get("/audit", response_model=list[AuditEventRead])
async def institution_audit_log(
    limit: int = Query(50, ge=1, le=200),
    before: datetime | None = None,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Everything done to this institution's accounts and settings, newest
    first — including by SOJIP staff, who appear only as "SOJIP platform
    team" (you're entitled to know your plan changed, not which employee
    changed it). Only ever this institution's own events."""
    _require_admin(ctx)
    stmt = (
        select(AuditEvent)
        .where(AuditEvent.tenant_id == ctx.tenant_id)
        .order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc())
        .limit(limit)
    )
    if before is not None:
        stmt = stmt.where(AuditEvent.created_at < before)
    return [
        AuditEventRead(
            id=e.id, created_at=e.created_at, scope=e.scope,
            actor="SOJIP platform team" if e.scope == SCOPE_PLATFORM else e.actor_email,
            action=e.action, target_type=e.target_type, target_id=e.target_id,
            target_label=e.target_label, tenant_id=e.tenant_id, detail=e.detail,
        )
        for e in (await db.execute(stmt)).scalars().all()
    ]


class DeleteUserRequest(BaseModel):
    confirm_email: EmailStr


@router.delete("/users/{user_id}")
async def delete_user(
    user_id: UUID,
    payload: DeleteUserRequest,
    background_tasks: BackgroundTasks,
    ctx: TenantContext = Depends(get_tenant_context),
    actor: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Permanently erase someone in this institution — their projects, scores
    and reviews go with them. Irreversible. Typing their email is required so a
    mis-click can't do it. (To erase yourself, use "Delete my account".)"""
    _require_admin(ctx)
    target = await _user_in_tenant(db, ctx, user_id)
    if target.id == actor.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail='To delete your own account use "Delete my account" on your profile.',
        )
    if target.is_platform_admin and not actor.is_platform_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a platform administrator can delete a platform administrator",
        )
    if str(payload.confirm_email).lower() != target.email.lower():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The email you typed doesn't match this person's email.",
        )
    await ensure_can_delete(db, target)
    leftovers = await delete_person(db, target, by="admin", actor=actor)
    background_tasks.add_task(finish_erasure, [leftovers])
    return {"deleted": True}
