"""
In-app notifications.

Deliberately minimal: a message, an optional link to the thing it's
about, who it's for, and whether they've read it. No email, no push —
just a signal the recipient sees next time they're in the app, for
things worth telling a student about without being annoying:
a teacher opening their project, or a Teacher Note sent directly to
them.
"""
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, UUIDMixin

if TYPE_CHECKING:
    from app.models.tenant import Tenant
    from app.models.user import User


class Notification(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "notifications"

    tenant_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    # Who sees this notification.
    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    # Who caused it (a teacher viewing a project, sending a note) — SET
    # NULL rather than CASCADE, since the notification itself should
    # outlive the actor's account existing.
    actor_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    message: Mapped[str] = mapped_column(String(500), nullable=False)
    # Relative in-app path, e.g. "/projects/my-app/idea" — the frontend
    # navigates here when the notification is clicked. Absolute URLs
    # never belong here; this is never rendered as a raw link out.
    link: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # Free-text category the frontend can use to pick an icon
    # ("project_viewed", "note_sent", ...) — not an enum, since new
    # kinds of notification are expected to keep showing up.
    kind: Mapped[str] = mapped_column(String(50), nullable=False)

    is_read: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )

    tenant: Mapped["Tenant"] = relationship("Tenant", foreign_keys=[tenant_id])
    user: Mapped["User"] = relationship("User", foreign_keys=[user_id])
    actor: Mapped["User | None"] = relationship("User", foreign_keys=[actor_id])

    def __repr__(self) -> str:
        return f"<Notification {self.kind} for {self.user_id}>"
