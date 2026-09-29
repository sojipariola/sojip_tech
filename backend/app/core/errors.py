"""
Errors the frontend must be able to tell apart.

A plain 401/403 says "no". These say WHY, in words a student can act on, plus a
machine-readable `code` so the app can show an explanation instead of silently
bouncing someone to the login page:

    institution_suspended   the institution's access has been paused
    account_deactivated     an administrator deactivated this account

Both are 403 (you ARE who you say you are; you're just not allowed in right now),
distinct from 401 (we don't know who you are). They are only ever raised for
someone who has proved who they are — a correct password, or a valid session —
so they can't be used to learn which institutions are suspended.
"""
from fastapi import HTTPException, status

INSTITUTION_SUSPENDED = "institution_suspended"
ACCOUNT_DEACTIVATED = "account_deactivated"
BLOCK_CODES = (INSTITUTION_SUSPENDED, ACCOUNT_DEACTIVATED)


class AccessBlocked(HTTPException):
    def __init__(self, code: str, message: str):
        super().__init__(status_code=status.HTTP_403_FORBIDDEN, detail=message)
        self.code = code


def blocked_message(code: str, role: str) -> str:
    """Plain words, tailored to who is reading: a student can't fix a suspension
    themselves, so they're pointed at the person who can ask SOJIP to."""
    is_admin = role == "admin"
    if code == INSTITUTION_SUSPENDED:
        if is_admin:
            return (
                "Your institution's access to SOJIP is currently suspended. Nothing has been "
                "deleted. Please contact SOJIP support to find out why and to have access restored."
            )
        return (
            "Your institution's access to SOJIP is currently suspended. Your work hasn't been "
            "deleted. Please contact your institution's administrator — they can ask SOJIP to "
            "restore access."
        )
    if is_admin:
        return (
            "Your account has been deactivated. Your work hasn't been deleted. Ask another "
            "administrator at your institution to reactivate it, or contact SOJIP support."
        )
    return (
        "Your account has been deactivated by your institution's administrator. Your work "
        "hasn't been deleted. Please contact your administrator to have it restored."
    )


def ensure_access(*, role: str, user_active: bool, tenant_active: bool) -> None:
    """Raise AccessBlocked unless this person may use SOJIP right now.
    A suspended institution takes precedence over a deactivated account."""
    if not tenant_active:
        raise AccessBlocked(INSTITUTION_SUSPENDED, blocked_message(INSTITUTION_SUSPENDED, role))
    if not user_active:
        raise AccessBlocked(ACCOUNT_DEACTIVATED, blocked_message(ACCOUNT_DEACTIVATED, role))
