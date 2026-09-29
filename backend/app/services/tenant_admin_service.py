"""
Administration logic shared by the platform console (/platform) and an
institution's own user management (/admin/users).

The rules that stop an institution locking itself out, or an admin
quietly reaching beyond their remit, live here rather than scattered
through endpoints — each one below has a test.
"""
from datetime import UTC, datetime
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.models.plan import STATUS_ACTIVE, STATUS_CANCELED, Plan, Subscription
from app.models.tenant import REGISTRATION_MODES, Tenant
from app.models.user import ROLES, SKILL_TIERS, User
from app.services.billing_periods import period_for_plan

ADMIN_ROLE = "admin"


def _bad_request(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)


def validate_role_and_tier(role: str | None, skill_tier: str | None) -> None:
    if role is not None and role not in ROLES:
        raise _bad_request(f"Invalid role. Must be one of: {', '.join(ROLES)}")
    if skill_tier is not None and skill_tier not in SKILL_TIERS:
        raise _bad_request(f"Invalid skill_tier. Must be one of: {', '.join(SKILL_TIERS)}")


# ─── Plans ───────────────────────────────────────────────

async def get_plan_or_404(db: AsyncSession, plan_slug: str) -> Plan:
    plan = (await db.execute(
        select(Plan).where(Plan.slug == plan_slug, Plan.is_active.is_(True))
    )).scalar_one_or_none()
    if plan is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail=f"Plan '{plan_slug}' not found"
        )
    return plan


async def set_tenant_plan(
    db: AsyncSession, tenant_id: UUID, plan_slug: str, *, note: str | None = None
) -> tuple[Subscription, Plan]:
    """Put a tenant on `plan_slug`. History is kept: the old subscription
    is marked canceled and a new one is created, never edited in place.
    Changing to the plan a tenant is already on is a no-op."""
    plan = await get_plan_or_404(db, plan_slug)

    now = datetime.now(UTC)
    current = (await db.execute(
        select(Subscription)
        .where(Subscription.tenant_id == tenant_id, Subscription.status == STATUS_ACTIVE)
        .order_by(Subscription.created_at.desc())
    )).scalars().all()

    if current and current[0].plan_id == plan.id and len(current) == 1:
        return current[0], plan
    for old in current:
        old.status = STATUS_CANCELED
        old.canceled_at = now

    period_start, period_end = period_for_plan(plan, now)
    sub = Subscription(
        tenant_id=tenant_id, plan_id=plan.id, status=STATUS_ACTIVE,
        current_period_start=period_start, current_period_end=period_end, note=note,
    )
    db.add(sub)
    await db.flush()
    return sub, plan


# ─── Tenants ─────────────────────────────────────────────

async def provision_tenant(
    db: AsyncSession, *, name: str, slug: str,
    admin_email: str, admin_full_name: str, admin_password: str,
    plan_slug: str, registration_mode: str,
) -> Tenant:
    """Create an institution, its first admin, and its subscription in
    one step. This is what "an institution gets its own space" means: a
    fully isolated tenant (every row it ever owns carries its tenant_id)
    that its admin can start administering immediately."""
    if registration_mode not in REGISTRATION_MODES:
        raise _bad_request(
            "Invalid registration_mode. Must be one of: " + ", ".join(REGISTRATION_MODES)
        )

    await get_plan_or_404(db, plan_slug)  # fail before anything is written

    if (await db.execute(select(Tenant.id).where(Tenant.slug == slug))).first() is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail=f"The slug '{slug}' is already taken"
        )

    tenant = Tenant(name=name, slug=slug, registration_mode=registration_mode)
    db.add(tenant)
    await db.flush()

    db.add(User(
        tenant_id=tenant.id, email=admin_email, full_name=admin_full_name,
        hashed_password=hash_password(admin_password),
        role=ADMIN_ROLE, skill_tier="professional",
    ))
    await db.flush()
    await set_tenant_plan(db, tenant.id, plan_slug, note="Provisioned by platform admin")
    return tenant


# ─── Users ───────────────────────────────────────────────

async def other_active_admin_count(db: AsyncSession, tenant_id: UUID, excluding: UUID) -> int:
    return int((await db.execute(
        select(func.count()).select_from(User).where(
            User.tenant_id == tenant_id,
            User.role == ADMIN_ROLE,
            User.is_active.is_(True),
            User.id != excluding,
        )
    )).scalar_one())


async def apply_user_update(
    db: AsyncSession, *, actor: User, target: User,
    role: str | None, skill_tier: str | None, is_active: bool | None,
) -> User:
    """Change a user's role, tier, or active flag, subject to the guard
    rails. The caller has already established that `target` is in the
    actor's tenant (or that the actor is a platform admin)."""
    validate_role_and_tier(role, skill_tier)

    if target.is_platform_admin and not actor.is_platform_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a platform administrator can modify a platform administrator",
        )

    changing_role = role is not None and role != target.role
    deactivating = is_active is False and target.is_active

    if target.id == actor.id and (changing_role or deactivating):
        raise _bad_request("You can't change your own role or deactivate your own account")

    # Never let an institution end up with nobody able to run it.
    removing_admin = target.role == ADMIN_ROLE and target.is_active and (
        (changing_role and role != ADMIN_ROLE) or deactivating
    )
    if removing_admin and await other_active_admin_count(db, target.tenant_id, target.id) == 0:
        raise _bad_request(
            "This is the institution's only active admin. Make someone else an admin first."
        )

    if role is not None:
        target.role = role
    if skill_tier is not None:
        target.skill_tier = skill_tier
    if is_active is not None:
        target.is_active = is_active
    await db.flush()
    return target
