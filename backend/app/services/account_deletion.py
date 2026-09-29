"""
Erasing a person, or a whole institution.

What deleting a PERSON removes (the database does the cascading, on purpose):
  their projects and everything in them, their game scores, their password
  reset tokens, the peer reviews they wrote, and the feedback ("remarks") they
  authored. Things that belong to the institution rather than to them —
  teacher notes, resources, deployments, releases — stay, with the author link
  cleared.

What it also does, because a database delete alone would leave them behind:
  * REDACTS them from the audit log. The trail of *what happened* is kept (a
    security record is worth keeping), but their email is replaced with
    "deleted-user" everywhere it appears, in actor, target and details.
  * removes their avatar file, and asks GitHub to revoke their token — both
    after the database change is committed (see the endpoints), because
    neither can be rolled back.

What it cannot do: backups. Deleted data survives in database backups until
they expire (BACKUP_KEEP_DAYS, 14 by default) — say so in the policy.
"""
import logging
from dataclasses import dataclass
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.audit_event import AuditEvent
from app.models.user import User
from app.services.avatar_service import delete_avatar
from app.services.github_revoke import revoke_github_grant

logger = logging.getLogger("sojip.erasure")

REDACTED = "deleted-user"


@dataclass
class Leftovers:
    """Things outside the database that the caller must clean up AFTER commit."""
    avatar_path: str | None
    github_token_encrypted: str | None


def _refuse(detail: str, code: int = status.HTTP_400_BAD_REQUEST) -> HTTPException:
    return HTTPException(status_code=code, detail=detail)


async def ensure_can_delete(db: AsyncSession, target: User) -> None:
    """Rules that stop an erasure from breaking the platform itself."""
    if target.is_platform_admin:
        raise _refuse(
            "A platform administrator account can't be deleted here — that would remove "
            "access to the platform console. Remove the platform-admin flag first."
        )
    if target.role == "admin" and target.is_active:
        others = (await db.execute(
            select(func.count()).select_from(User).where(
                User.tenant_id == target.tenant_id, User.role == "admin",
                User.is_active.is_(True), User.id != target.id,
            )
        )).scalar_one()
        if others == 0:
            raise _refuse(
                "This is the institution's only active admin. Make someone else an admin "
                "first, or ask SOJIP to close the institution."
            )


async def redact_audit_for_user(db: AsyncSession, user_id: UUID, email: str) -> None:
    """Remove a person's identity from the audit log while keeping the events."""
    await db.execute(
        text("UPDATE audit_events SET actor_email = :r "
             "WHERE actor_id = :uid OR actor_email = :email"),
        {"r": REDACTED, "uid": user_id, "email": email},
    )
    await db.execute(
        text("UPDATE audit_events SET target_label = :r "
             "WHERE (target_type = 'user' AND target_id = :uid) OR target_label = :email"),
        {"r": REDACTED, "uid": user_id, "email": email},
    )
    # Emails can also sit inside the JSON details (e.g. "first_admin").
    await db.execute(
        text("UPDATE audit_events SET detail = replace(detail::text, :email, :r)::jsonb "
             "WHERE detail::text LIKE :pattern"),
        {"email": email, "r": REDACTED, "pattern": f"%{email}%"},
    )


async def delete_person(
    db: AsyncSession, target: User, *, by: str, actor: User | None
) -> Leftovers:
    """Erase `target`. `by` is "self" or "admin" (recorded, without the email).
    The caller has already run ensure_can_delete and confirmed intent."""
    leftovers = Leftovers(target.avatar_path, target.github_token_encrypted)
    user_id, tenant_id, role = target.id, target.tenant_id, target.role

    await redact_audit_for_user(db, user_id, target.email)
    await db.execute(delete(User).where(User.id == user_id))   # the database cascades the rest

    # A record that it happened, containing no personal data.
    db.add(AuditEvent(
        tenant_id=tenant_id,
        scope="self" if by == "self" else "institution",
        actor_id=None if by == "self" else (actor.id if actor else None),
        actor_email=REDACTED if by == "self" else (actor.email if actor else REDACTED),
        action="user.deleted", target_type="user", target_id=user_id, target_label=REDACTED,
        detail={"role": role, "requested_by": by},
    ))
    await db.flush()
    return leftovers


async def delete_institution(db: AsyncSession, tenant_id: UUID) -> tuple[list[Leftovers], dict]:
    """Erase a whole institution. Everything it owns cascades from the tenant
    row; the audit trail of the deletion survives (tenant_id is set to null)."""
    users = (await db.execute(select(User).where(User.tenant_id == tenant_id))).scalars().all()
    leftovers = [Leftovers(u.avatar_path, u.github_token_encrypted) for u in users]
    for u in users:
        await redact_audit_for_user(db, u.id, u.email)
    counts = {"users": len(users)}
    await db.execute(text("DELETE FROM tenants WHERE id = :t"), {"t": tenant_id})
    await db.flush()
    return leftovers, counts



async def finish_erasure(items: list[Leftovers]) -> None:
    """Clean up what the database delete couldn't: avatar files, and GitHub
    grants. Run AFTER the deletion has committed (as a background task) —
    neither can be rolled back, so they must never happen for a delete that
    then fails. Never raises: a leftover file must not undo an erasure."""
    for item in items:
        try:
            delete_avatar(item.avatar_path)
        except OSError as e:
            logger.warning("could not remove avatar file (%s)", type(e).__name__)
        if item.github_token_encrypted:
            await revoke_github_grant(item.github_token_encrypted)
