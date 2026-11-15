"""
A user's own notifications. Always scoped to the caller — there is no
"view someone else's notifications" here, for anyone, including staff.
"""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_tenant_context, get_tenant_db
from app.core.tenant_context import TenantContext
from app.models.notification import Notification
from app.schemas.notification import NotificationRead

router = APIRouter()


@router.get("", response_model=list[NotificationRead])
async def list_my_notifications(
    unread_only: bool = False,
    limit: int = 50,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    stmt = select(Notification).where(
        Notification.tenant_id == ctx.tenant_id,
        Notification.user_id == ctx.user_id,
    )
    if unread_only:
        stmt = stmt.where(Notification.is_read.is_(False))
    stmt = stmt.order_by(Notification.created_at.desc()).limit(min(limit, 200))
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/unread-count")
async def unread_count(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    stmt = select(Notification.id).where(
        Notification.tenant_id == ctx.tenant_id,
        Notification.user_id == ctx.user_id,
        Notification.is_read.is_(False),
    )
    result = await db.execute(stmt)
    return {"count": len(result.all())}


@router.post("/{notification_id}/read", response_model=NotificationRead)
async def mark_read(
    notification_id: UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    stmt = select(Notification).where(
        Notification.id == notification_id,
        Notification.tenant_id == ctx.tenant_id,
        Notification.user_id == ctx.user_id,
    )
    notif = (await db.execute(stmt)).scalar_one_or_none()
    if notif is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    notif.is_read = True
    await db.flush()
    await db.refresh(notif)
    return notif


@router.post("/read-all")
async def mark_all_read(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    await db.execute(
        update(Notification)
        .where(
            Notification.tenant_id == ctx.tenant_id,
            Notification.user_id == ctx.user_id,
            Notification.is_read.is_(False),
        )
        .values(is_read=True)
    )
    await db.flush()
    return {"status": "ok"}
