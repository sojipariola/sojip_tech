"""
One account, one login page: when single sign-on with Sojip Skillpath is switched on,
Skillpath (www.sojip.tech) is where every account lives. People sign up, sign in, reset
passwords and change email there, and Skillpath's admins set each person's institution and
role, which this site applies at every sign-in (endpoints/skillpath_sso.py).

So while it's on, this site's own password and account routes refuse, with a pointer to
Skillpath. With it off (local development, tests, a site without Skillpath), they work as before.
"""
from fastapi import HTTPException, status

from app.config import settings


def skillpath_only() -> bool:
    return bool(settings.skillpath_sso_url and settings.skillpath_client_secret)


def skillpath_url(path: str = "") -> str:
    return settings.skillpath_sso_url.rstrip("/") + path


def refuse_local_accounts() -> None:
    """FastAPI dependency for routes that only make sense with this site's own passwords."""
    if skillpath_only():
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail=("Accounts are managed at Sojip Skillpath. "
                    f"Sign in at {skillpath_url('/login')}."),
        )


def refuse_role_change() -> None:
    if skillpath_only():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=("Roles and institutions are set in Sojip Skillpath (Admin → Users) and applied "
                    "the next time the person signs in."),
        )
