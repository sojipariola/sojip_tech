"""Recording administrative actions. See app.models.audit_event."""
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_event import AuditEvent
from app.models.user import User


async def record_audit(
    db: AsyncSession,
    *,
    actor: User,
    scope: str,
    action: str,
    target_type: str,
    target_id: UUID | None = None,
    target_label: str = "",
    tenant_id: UUID | None = None,
    detail: dict | None = None,
) -> AuditEvent:
    """Add an audit row to the CURRENT transaction.

    It shares the session (and so the commit) of the action it describes:
    if the action fails and rolls back, no row is left claiming it happened;
    if it succeeds, the row is committed with it. Call this only after the
    action has actually been carried out.

    `detail` is for before/after values of settings (a role, a plan). Never
    put a password, a reset link or a token in it.
    """
    event = AuditEvent(
        tenant_id=tenant_id, scope=scope, actor_id=actor.id, actor_email=actor.email,
        action=action, target_type=target_type, target_id=target_id,
        target_label=target_label, detail=detail or {},
    )
    db.add(event)
    await db.flush()
    return event
