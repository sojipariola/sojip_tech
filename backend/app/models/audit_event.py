"""
The audit log: an append-only record of administrative actions.

Every row says WHO did WHAT to WHOM and WHEN — enough to answer "who
suspended this institution?", "when did that account become a teacher?",
"was that reset link ever used?". It deliberately records the action, not
the data: details hold before/after values of *settings* (a role, a plan),
never passwords, reset links, or anything a student wrote.

Append-only is enforced by the application: nothing exposes an update or
delete. (A database administrator can of course still alter rows — this
protects against mistakes and casual tampering, not against them.)
"""
from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, UUIDMixin

SCOPE_PLATFORM = "platform"        # a SOJIP operator, via /platform
SCOPE_INSTITUTION = "institution"  # an institution's own admin, via /admin
SCOPE_SELF = "self"                # the person themselves (e.g. finishing a reset)


class AuditEvent(Base, UUIDMixin):
    __tablename__ = "audit_events"

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )

    # The institution the action was ABOUT (not where the actor lives).
    # SET NULL rather than CASCADE: the record should outlive a deleted
    # institution.
    tenant_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="SET NULL"),
        nullable=True, index=True,
    )
    scope: Mapped[str] = mapped_column(String(20), nullable=False)

    actor_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True,
    )
    # Snapshot, so the record still reads correctly if the account is later
    # renamed or removed.
    actor_email: Mapped[str] = mapped_column(String(255), nullable=False)

    action: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    target_type: Mapped[str] = mapped_column(String(30), nullable=False)
    target_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    target_label: Mapped[str] = mapped_column(String(255), nullable=False, default="")

    detail: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=dict, server_default="{}"
    )
