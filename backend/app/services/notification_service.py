"""
Small, deliberately dumb notification helper: build the rows, add them
to the session, let the caller commit/flush as part of its own
transaction. No delivery mechanism beyond "the row exists" — the
frontend polls GET /notifications.
"""
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.notification import Notification


def notify(
    db: AsyncSession,
    *,
    tenant_id: UUID,
    user_ids: list[UUID],
    actor_id: UUID | None,
    message: str,
    kind: str,
    link: str | None = None,
) -> None:
    """Queue one notification per recipient. Caller still owns the flush/commit."""
    for uid in user_ids:
        db.add(Notification(
            tenant_id=tenant_id,
            user_id=uid,
            actor_id=actor_id,
            message=message,
            link=link,
            kind=kind,
        ))
