from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.database import get_db
from app.core.errors import ensure_access
from app.models.tenant import Tenant
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """
    Decodes the JWT, extracts `sub` (user_id) and `tid` (tenant_id),
    and loads the User. Raises 401 if any step fails.
    """
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = credentials.credentials
    try:
        payload = jwt.decode(
            token, settings.secret_key, algorithms=[settings.jwt_algorithm]
        )
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user_id = payload.get("sub")
    tenant_id = payload.get("tid")
    if not user_id or not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing required claims (sub, tid)",
        )

    # Re-checked on EVERY request, not just at login: tokens live 24 hours,
    # so without the tenant check a suspended institution's people would
    # keep full access until their tokens expired.
    stmt = (
        select(User, Tenant.is_active)
        .join(Tenant, Tenant.id == User.tenant_id)
        .where(User.id == UUID(user_id), User.tenant_id == UUID(tenant_id))
    )
    row = (await db.execute(stmt)).first()
    if row is None:
        # No such person (e.g. their account was deleted): we don't know who this is.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )
    user, tenant_active = row
    # A valid token proves who they are, so now we can say WHY they're refused —
    # 403 with a code, not a bare 401 that would silently log them out.
    ensure_access(role=user.role, user_active=user.is_active, tenant_active=tenant_active)
    return user
