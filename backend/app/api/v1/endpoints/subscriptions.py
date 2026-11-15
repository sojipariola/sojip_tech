"""
Subscription endpoints.

Which plan a tenant is on.

  GET    /subscriptions/me           — the current tenant's active subscription
  PATCH  /subscriptions/me           — change the current tenant's plan
  GET    /subscriptions/tenant/{id}  — a specific tenant's subscription

Who may do what:
  * Anyone signed in can read their own institution's subscription.
  * An institution admin can move their institution DOWN to a free plan.
    They cannot put it on a paid plan themselves: there is no payment step
    yet, so that would be a free upgrade for anyone with an admin account.
    Paid plans are set by the SOJIP platform team (PUT /platform/tenants/
    {id}/plan, which is audited).
  * Only a platform admin can read another institution's subscription.
"""
from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_current_user, get_tenant_context, get_tenant_db
from app.core.tenant_context import TenantContext
from app.models.plan import (
    STATUS_ACTIVE,
    STATUS_CANCELED,
    STATUS_TRIALING,
    Plan,
    Subscription,
)
from app.models.user import User
from app.schemas.billing import (
    PlanRead,
    SubscriptionChange,
    SubscriptionRead,
    SubscriptionWithPlan,
)
from app.services.billing_periods import period_for_plan

router = APIRouter()

ADMIN_ROLES = {"admin"}
ACTIVE_STATUSES = (STATUS_ACTIVE, STATUS_TRIALING)


def _ensure_admin(ctx: TenantContext) -> None:
    if ctx.role not in ADMIN_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin only",
        )


def _is_platform_admin(user: User) -> bool:
    """Same two-part rule as dependencies/platform.py: the flag AND the role."""
    return bool(user.is_platform_admin and user.role == "admin")


async def _load_active_subscription(
    tenant_id: UUID, db: AsyncSession
) -> tuple[Subscription, Plan] | None:
    stmt = (
        select(Subscription, Plan)
        .join(Plan, Plan.id == Subscription.plan_id)
        .where(
            Subscription.tenant_id == tenant_id,
            Subscription.status.in_(ACTIVE_STATUSES),
        )
        .limit(1)
    )
    return (await db.execute(stmt)).first()


@router.get("/me", response_model=SubscriptionWithPlan)
async def get_my_subscription(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Return the current tenant's active subscription with its plan."""
    row = await _load_active_subscription(ctx.tenant_id, db)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active subscription for this tenant",
        )
    sub, plan = row
    return SubscriptionWithPlan(
        **SubscriptionRead.model_validate(sub).model_dump(),
        plan=PlanRead.model_validate(plan),
    )


@router.patch("/me", response_model=SubscriptionWithPlan)
async def change_my_subscription(
    payload: SubscriptionChange,
    ctx: TenantContext = Depends(get_tenant_context),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """
    Admin-only. Change the current tenant's plan.

    An institution admin may only move to a free plan; paid plans (and an
    explicit `status`) are for platform admins — see the module docstring.

    Marks the old subscription as `canceled` and creates a new one on the
    target plan. Keeps history rather than mutating in place.
    """
    _ensure_admin(ctx)
    is_platform_admin = _is_platform_admin(user)
    if payload.status is not None and not is_platform_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the SOJIP platform team can set a subscription's status.",
        )

    # Resolve target plan
    stmt = select(Plan).where(Plan.slug == payload.plan_slug)
    target_plan = (await db.execute(stmt)).scalar_one_or_none()
    if target_plan is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Plan '{payload.plan_slug}' not found",
        )

    if not target_plan.is_free and not is_platform_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Paid plans are set up by the SOJIP team. Contact us to move "
                "your institution to this plan."
            ),
        )

    now = datetime.now(UTC)

    # Cancel the existing active subscription if present
    existing = await _load_active_subscription(ctx.tenant_id, db)
    if existing is not None:
        old_sub, old_plan = existing
        if old_plan.id == target_plan.id:
            # Same plan — nothing to do
            return SubscriptionWithPlan(
                **SubscriptionRead.model_validate(old_sub).model_dump(),
                plan=PlanRead.model_validate(old_plan),
            )
        old_sub.status = STATUS_CANCELED
        old_sub.canceled_at = now

    new_status = payload.status or STATUS_ACTIVE
    period_start, period_end = period_for_plan(target_plan, now)
    sub = Subscription(
        tenant_id=ctx.tenant_id,
        plan_id=target_plan.id,
        status=new_status,
        current_period_start=period_start,
        current_period_end=period_end,
        note=payload.note,
    )
    db.add(sub)
    await db.flush()
    await db.refresh(sub)

    return SubscriptionWithPlan(
        **SubscriptionRead.model_validate(sub).model_dump(),
        plan=PlanRead.model_validate(target_plan),
    )


@router.get("/tenant/{tenant_id}", response_model=SubscriptionWithPlan)
async def get_tenant_subscription(
    tenant_id: UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """
    Read a tenant's subscription by id.

    This crosses tenant boundaries (there is no tenant filter on the query),
    so it is for platform admins only. An institution admin may use it for
    their OWN institution; anyone else's is reported as not found, so the
    endpoint can't be used to discover which institutions exist.
    """
    _ensure_admin(ctx)
    if tenant_id != ctx.tenant_id and not _is_platform_admin(user):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active subscription for that tenant",
        )

    row = await _load_active_subscription(tenant_id, db)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No active subscription for that tenant",
        )
    sub, plan = row
    return SubscriptionWithPlan(
        **SubscriptionRead.model_validate(sub).model_dump(),
        plan=PlanRead.model_validate(plan),
    )
