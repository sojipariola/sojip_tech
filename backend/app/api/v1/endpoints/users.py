"""
User endpoints.

The student roster a teacher/admin uses to decide who to push a project
to, plus self-service profile actions (avatar upload/removal).
"""
from datetime import UTC, datetime
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_current_user, get_tenant_context, get_tenant_db
from app.core.security import verify_password
from app.core.sign_in_mode import refuse_local_accounts, skillpath_only
from app.core.tenant_context import TenantContext
from app.models.audit_event import SCOPE_SELF
from app.models.project import Project
from app.models.user import User
from app.schemas.auth import UserRead
from app.schemas.user import StudentSummary
from app.services.account_deletion import delete_person, ensure_can_delete, finish_erasure
from app.services.audit_service import record_audit
from app.services.avatar_service import AvatarError, delete_avatar, save_avatar
from app.services.data_export import build_user_export
from app.services.email_change import confirmation_link, start_email_change
from app.services.email_service import send_email_change_confirmation
from app.services.rate_limiter import throttle_action

router = APIRouter()

STAFF_ROLES = {"teacher", "admin"}


@router.get("/students", response_model=list[StudentSummary])
async def list_students(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Every student in the tenant, with how many projects they own —
    enough context to decide who needs a project pushed to them."""
    if ctx.role not in STAFF_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only teachers and admins can view the student roster",
        )

    counts_result = await db.execute(
        select(Project.owner_id, func.count())
        .where(Project.tenant_id == ctx.tenant_id)
        .group_by(Project.owner_id)
    )
    counts_by_owner = dict(counts_result.all())

    students_result = await db.execute(
        select(User)
        .where(User.tenant_id == ctx.tenant_id, User.role == "student")
        .order_by(User.full_name.asc())
    )
    students = list(students_result.scalars().all())

    return [
        StudentSummary(
            id=s.id,
            full_name=s.full_name,
            email=s.email,
            skill_tier=s.skill_tier,
            project_count=counts_by_owner.get(s.id, 0),
        )
        for s in students
    ]


@router.get("/students/{student_id}/projects")
async def list_student_projects(
    student_id: UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    """
    A specific student's projects — the drill-down from the roster's
    project count. Teacher/admin only, same as the roster itself; a
    student id from another tenant 404s rather than leaking whether
    it exists.
    """
    if ctx.role not in STAFF_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only teachers and admins can view a student's projects",
        )

    student = (await db.execute(
        select(User).where(
            User.id == student_id, User.tenant_id == ctx.tenant_id, User.role == "student"
        )
    )).scalar_one_or_none()
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")

    projects_result = await db.execute(
        select(Project)
        .where(Project.tenant_id == ctx.tenant_id, Project.owner_id == student_id)
        .order_by(Project.updated_at.desc())
    )
    projects = list(projects_result.scalars().all())

    return {
        "student": {"id": student.id, "full_name": student.full_name},
        "projects": [
            {
                "id": p.id,
                "name": p.name,
                "slug": p.slug,
                "current_phase": p.current_phase,
                "updated_at": p.updated_at,
            }
            for p in projects
        ],
    }


MAX_AVATAR_BYTES = 5 * 1024 * 1024  # keep in sync with avatar_service.MAX_UPLOAD_BYTES
ALLOWED_AVATAR_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


@router.post("/me/avatar", response_model=UserRead)
async def upload_my_avatar(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """
    Upload a profile picture. Replaces any existing one — the stored
    filename is always the user's own id, so a re-upload simply
    overwrites it; there's never a stale file left behind to clean up.
    """
    if file.content_type not in ALLOWED_AVATAR_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please upload a JPEG, PNG, WebP, or GIF image.",
        )
    # Reject an oversized upload before reading it fully into memory,
    # when the client sent a size we can check (not all clients do).
    if file.size is not None and file.size > MAX_AVATAR_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Image is too large — max {MAX_AVATAR_BYTES // (1024 * 1024)}MB.",
        )

    raw_bytes = await file.read()
    try:
        relative_path = save_avatar(user.id, raw_bytes)
    except AvatarError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)) from e

    user.avatar_path = relative_path
    await db.flush()

    return UserRead.from_user(user)


@router.delete("/me/avatar", response_model=UserRead)
async def delete_my_avatar(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Remove the current profile picture — the frontend falls back to
    an initials-based placeholder once avatar_url is null again."""
    delete_avatar(user.avatar_path)
    user.avatar_path = None
    await db.flush()

    return UserRead.from_user(user)


@router.get("/me/export")
async def export_my_data(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Download everything SOJIP holds about you, as a JSON file.

    Limited to a few downloads an hour (it's a heavy query). Other people's
    names are left out — see app.services.data_export.
    """
    await throttle_action("export", str(user.id), 5, 3600, "data export requests")
    data = await build_user_export(db, user)
    await record_audit(
        db, actor=user, scope=SCOPE_SELF, action="user.data_exported", tenant_id=user.tenant_id,
        target_type="user", target_id=user.id, target_label=user.email,
    )
    filename = f"sojip-data-{datetime.now(UTC):%Y-%m-%d}.json"
    return JSONResponse(
        jsonable_encoder(data),
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


class DeleteAccountRequest(BaseModel):
    # This site's password; or, when accounts live at Sojip Skillpath (and so have no
    # password here), the account's email address typed out.
    password: str = ""
    confirm_email: str = ""


@router.delete("/me")
async def delete_my_account(
    payload: DeleteAccountRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Permanently delete your account and your data.

    Asks for your password again (a stolen session shouldn't be able to erase
    an account), and limits wrong guesses. Irreversible.
    """
    throttle = await throttle_action(
        "delete-account", str(user.id), 8, 900, "attempts to delete this account"
    )
    if skillpath_only():
        if payload.confirm_email.strip().lower() != user.email.lower():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Type your account's email address exactly to confirm.",
            )
    elif not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="That password isn't right."
        )
    await throttle.succeeded()

    await ensure_can_delete(db, user)
    leftovers = await delete_person(db, user, by="self", actor=None)
    background_tasks.add_task(finish_erasure, [leftovers])
    return {
        "deleted": True,
        "message": (
            "Your account and data have been deleted. Copies in our database backups "
            "are removed as those backups expire."
        ),
        "github_revocation_requested": bool(leftovers.github_token_encrypted),
    }


def clean_name(raw: str) -> str:
    """Collapse runs of whitespace (including newlines) so a name is one tidy line."""
    return " ".join(raw.split())


class ProfileUpdate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=255)


@router.patch("/me", response_model=UserRead)
async def update_my_profile(
    payload: ProfileUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Correct your own name. (Your email has its own, confirmed, flow.)"""
    name = clean_name(payload.full_name)
    if len(name) < 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Please enter your name."
        )
    row = (await db.execute(select(User).where(User.id == user.id))).scalar_one()
    if name != row.full_name:
        row.full_name = name
        await db.flush()
        # Records THAT it changed, not the names — they're personal data too.
        await record_audit(
            db, actor=row, scope=SCOPE_SELF, action="user.profile_updated",
            tenant_id=row.tenant_id, target_type="user", target_id=row.id,
            target_label=row.email, detail={"changed": ["full_name"]},
        )
    return UserRead.from_user(row)


class EmailChangeRequest(BaseModel):
    new_email: EmailStr
    password: str


@router.post("/me/email-change", dependencies=[Depends(refuse_local_accounts)])
async def request_my_email_change(
    payload: EmailChangeRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Start changing your sign-in email. Needs your password; a confirmation
    link goes to the NEW address and nothing changes until you follow it.

    The answer is the same whether or not the address can be used, so this
    can't be used to find out who has an account.
    """
    throttle = await throttle_action(
        "profile-password", str(user.id), 8, 900, "attempts to change your email"
    )
    if not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail="That password isn't right."
        )
    await throttle.succeeded()

    row = (await db.execute(select(User).where(User.id == user.id))).scalar_one()
    raw = await start_email_change(db, row, str(payload.new_email))
    if raw:
        background_tasks.add_task(
            send_email_change_confirmation, str(payload.new_email), confirmation_link(raw)
        )
    return {
        "message": (
            "If that address can be used, we've sent a confirmation link to it. "
            "Your email stays the same until you follow the link."
        )
    }
