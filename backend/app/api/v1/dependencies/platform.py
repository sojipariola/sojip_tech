"""Access control for the cross-tenant /platform API."""
from fastapi import Depends, HTTPException, status

from app.api.v1.dependencies.auth import get_current_user
from app.models.user import User


async def require_platform_admin(user: User = Depends(get_current_user)) -> User:
    """Only the SOJIP company's own operators may use /platform.

    Two independent conditions, both re-read from the database on every
    request (get_current_user loads the row fresh): the platform-admin
    flag, AND the admin role. A flag alone on, say, a student account
    would still not be enough — defence in depth against a bad data fix.
    """
    if not (user.is_platform_admin and user.role == "admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Platform administrators only",
        )
    return user
