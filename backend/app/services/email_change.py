"""
Changing the email address an account signs in with.

Never applied directly. The person asks (having re-entered their password), a
single-use link goes to the NEW address, and only following it makes the
change — so a typo can't lock anyone out, and someone with a stolen session
can't quietly redirect the account (they'd need the new mailbox too, and the
old address is told afterwards).

Rules enforced here (each has a test):
* the address must be free within the institution, checked when asked AND again
  when confirmed (someone may have taken it in between);
* asking for an address that's taken must look identical to asking for a free
  one — otherwise the form is a way to find out who has an account;
* confirming retires every other pending request AND every outstanding
  password-reset link, so nothing sent to the old mailbox works afterwards;
* links are single-use and expire in an hour; only their hash is stored.
"""
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.email_change_token import EmailChangeToken
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from app.services.password_reset import hash_token

EMAIL_CHANGE_TTL = timedelta(hours=1)


async def email_is_taken(
    db: AsyncSession, tenant_id, email: str, *, excluding_user_id=None
) -> bool:
    """Case-insensitive, within one institution."""
    stmt = select(User.id).where(
        User.tenant_id == tenant_id, func.lower(User.email) == email.strip().lower()
    )
    if excluding_user_id is not None:
        stmt = stmt.where(User.id != excluding_user_id)
    return (await db.execute(stmt.limit(1))).first() is not None


async def retire_outstanding_tokens(db: AsyncSession, user_id) -> None:
    """Make every unused reset / email-change link for this person worthless."""
    now = datetime.now(UTC)
    await db.execute(
        update(PasswordResetToken)
        .where(PasswordResetToken.user_id == user_id, PasswordResetToken.used_at.is_(None))
        .values(used_at=now)
    )
    await db.execute(
        update(EmailChangeToken)
        .where(EmailChangeToken.user_id == user_id, EmailChangeToken.used_at.is_(None))
        .values(used_at=now)
    )


async def start_email_change(db: AsyncSession, user: User, new_email: str) -> str | None:
    """Record the request. Returns the raw token to email to `new_email`, or
    None when nothing should be sent (same address, or it's already taken) —
    the caller answers identically either way."""
    new_email = new_email.strip()
    if new_email.lower() == user.email.lower():
        return None
    if await email_is_taken(db, user.tenant_id, new_email, excluding_user_id=user.id):
        return None

    # Only the latest request is live.
    await db.execute(
        update(EmailChangeToken)
        .where(EmailChangeToken.user_id == user.id, EmailChangeToken.used_at.is_(None))
        .values(used_at=datetime.now(UTC))
    )
    raw = secrets.token_urlsafe(32)
    db.add(EmailChangeToken(
        user_id=user.id, new_email=new_email, token_hash=hash_token(raw),
        expires_at=datetime.now(UTC) + EMAIL_CHANGE_TTL,
    ))
    await db.flush()
    return raw


def confirmation_link(raw_token: str) -> str:
    return f"{settings.frontend_url}/confirm-email?token={raw_token}"


async def confirm_email_change(db: AsyncSession, raw_token: str) -> tuple[User, str]:
    """Apply the change. Returns (user, old_email)."""
    invalid = HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST, detail="This link is invalid or has expired."
    )
    row = (await db.execute(
        select(EmailChangeToken).where(EmailChangeToken.token_hash == hash_token(raw_token))
    )).scalar_one_or_none()
    if row is None or row.used_at is not None or row.expires_at <= datetime.now(UTC):
        raise invalid

    user = (await db.execute(
        select(User).where(User.id == row.user_id, User.is_active.is_(True))
    )).scalar_one_or_none()
    if user is None:
        raise invalid
    if await email_is_taken(db, user.tenant_id, row.new_email, excluding_user_id=user.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That email address is now used by another account.",
        )

    old_email = user.email
    user.email = row.new_email
    await retire_outstanding_tokens(db, user.id)     # includes this very token
    await db.flush()
    return user, old_email
