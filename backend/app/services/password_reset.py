"""Password-reset tokens: issue and hash. Shared by the self-service
"forgot password" flow and the admin "issue a reset link" actions."""
import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User

RESET_TOKEN_TTL = timedelta(hours=1)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


async def issue_reset_link(db: AsyncSession, user: User) -> str:
    """Create a single-use reset token for `user` and return the full link.
    Only the token's hash is stored — the raw value exists only in the
    returned link."""
    raw_token = secrets.token_urlsafe(32)
    db.add(PasswordResetToken(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=datetime.now(UTC) + RESET_TOKEN_TTL,
    ))
    await db.flush()
    return f"{settings.frontend_url}/reset-password?token={raw_token}"
