"""
Pending email-address changes.

Changing the address someone signs in with (and receives reset links at) is
account-takeover territory, so it is never applied directly: the person asks,
a single-use link goes to the NEW address, and only following that link makes
the change. As with password-reset tokens, only the SHA-256 hash of the token
is stored — the raw value exists only in the email.
"""
from datetime import datetime
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, TimestampMixin, UUIDMixin


class EmailChangeToken(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "email_change_tokens"

    user_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    new_email: Mapped[str] = mapped_column(String(255), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
