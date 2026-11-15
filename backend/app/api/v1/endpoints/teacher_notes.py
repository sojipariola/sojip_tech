"""
Teacher notes endpoints.

Read access: any authenticated user in the tenant.
Write access: teacher or admin role only.

Several notes can be published for the same phase at once (e.g. one
per tech-curriculum topic a class is using) — students only ever see
published notes, never drafts.
"""
from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_tenant_context, get_tenant_db
from app.core.phases import PHASE_ORDER
from app.core.tenant_context import TenantContext
from app.models.teacher_note import TeacherNote
from app.models.user import User
from app.repositories.teacher_note import TeacherNoteRepository
from app.schemas.teacher_note import (
    TeacherNoteCreate,
    TeacherNoteRead,
    TeacherNoteSend,
    TeacherNoteUpdate,
)
from app.services.notification_service import notify
from app.services.pdf_service import PdfGenerationError, render_markdown_to_pdf

router = APIRouter()

WRITE_ROLES = {"teacher", "admin"}


def _ensure_can_write(ctx: TenantContext) -> None:
    if ctx.role not in WRITE_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only teachers and admins can write notes",
        )


def _note_to_pdf_response(note: TeacherNote) -> Response:
    if not note.pdf_downloadable:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This note isn't available as a PDF.",
        )
    sections = []
    if note.links:
        link_lines = "\n".join(f"- [{link['label']}]({link['url']})" for link in note.links)
        sections.append(("Resources", link_lines))
    try:
        pdf_bytes = render_markdown_to_pdf(
            title=note.title,
            body_markdown=note.body,
            subtitle=f"SOJIP Teacher Note — {note.phase.capitalize()} Phase",
            sections=sections,
        )
    except PdfGenerationError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Couldn't generate the PDF right now: {e}",
        ) from e

    filename = f"{note.phase}-{note.id}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("", response_model=list[TeacherNoteRead])
async def list_notes(
    include_drafts: bool = False,
    topic: str | None = None,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    """List notes visible to the caller. Drafts are teacher-only."""
    repo = TeacherNoteRepository(db, ctx)
    if include_drafts and ctx.role not in WRITE_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only teachers can view drafts",
        )
    return await repo.list_for_tenant(include_drafts=include_drafts, topic=topic)


@router.get("/phase/{phase}", response_model=list[TeacherNoteRead])
async def get_notes_for_phase(
    phase: str,
    topic: str | None = None,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    """
    Return every note actually sent for a phase, optionally narrowed to
    one topic. Several notes can be sent for the same phase at once
    (e.g. one per tech stack a class is using) — a student only ever
    sees ones a teacher has published AND sent, and only the ones sent
    to them specifically if a note was targeted rather than
    class-wide. Staff see every sent note, without the per-student
    targeting filter, since they need full visibility regardless of
    who a note was aimed at.
    """
    if phase not in PHASE_ORDER:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown phase '{phase}'",
        )
    repo = TeacherNoteRepository(db, ctx)
    student_filter = ctx.user_id if ctx.role not in WRITE_ROLES else None
    return await repo.list_published_for_phase(phase, topic=topic, student_user_id=student_filter)


@router.get("/{note_id}/pdf")
async def download_note(
    note_id: UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Download a single note (by id) as a PDF."""
    repo = TeacherNoteRepository(db, ctx)
    note = await repo.get_by_id(note_id)
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    if not note.is_published and ctx.role not in WRITE_ROLES:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    return _note_to_pdf_response(note)


@router.post("", response_model=TeacherNoteRead,
             status_code=status.HTTP_201_CREATED)
async def create_note(
    payload: TeacherNoteCreate,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    _ensure_can_write(ctx)

    if payload.phase not in PHASE_ORDER:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"phase must be one of: {', '.join(PHASE_ORDER)}",
        )

    note = TeacherNote(
        tenant_id=ctx.tenant_id,
        phase=payload.phase,
        topic=payload.topic,
        author_id=ctx.user_id,
        title=payload.title,
        body=payload.body,
        links=[link.model_dump() for link in payload.links],
        is_published=payload.is_published,
        pdf_downloadable=payload.pdf_downloadable,
    )
    db.add(note)
    await db.flush()
    await db.refresh(note)
    return note


@router.patch("/{note_id}", response_model=TeacherNoteRead)
async def update_note(
    note_id: UUID,
    payload: TeacherNoteUpdate,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    _ensure_can_write(ctx)

    repo = TeacherNoteRepository(db, ctx)
    note = await repo.get_by_id(note_id)
    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found",
        )

    if payload.topic is not None:
        note.topic = payload.topic
    if payload.title is not None:
        note.title = payload.title
    if payload.body is not None:
        note.body = payload.body
    if payload.links is not None:
        note.links = [link.model_dump() for link in payload.links]
    if payload.pdf_downloadable is not None:
        note.pdf_downloadable = payload.pdf_downloadable
    if payload.is_published is not None:
        note.is_published = payload.is_published

    await db.flush()
    await db.refresh(note)
    return note


@router.post("/{note_id}/send", response_model=TeacherNoteRead)
async def send_note(
    note_id: UUID,
    payload: TeacherNoteSend,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    """
    Make a published note actually visible to students — the whole
    class by default, or a specific list of students. Publishing alone
    (is_published=True) never does this on its own; see
    TeacherNote.sent_at's docstring for the full reasoning. Safe to
    call again on an already-sent note to change who it goes to, or to
    re-send unchanged (e.g. to add a couple of students to an already
    class-wide note by re-sending with recipient_user_ids=None stays
    class-wide, not additive — each call sets recipients from scratch).
    """
    _ensure_can_write(ctx)

    repo = TeacherNoteRepository(db, ctx)
    note = await repo.get_by_id(note_id)
    if note is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Note not found")
    if not note.is_published:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Publish the note before sending it.",
        )

    recipient_ids: list[UUID] | None = None
    if payload.recipient_user_ids:
        result = await db.execute(
            select(User.id).where(
                User.tenant_id == ctx.tenant_id,
                User.role == "student",
                User.id.in_(payload.recipient_user_ids),
            )
        )
        valid_ids = {row[0] for row in result.all()}
        invalid = set(payload.recipient_user_ids) - valid_ids
        if invalid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Not students in this institution: {sorted(str(i) for i in invalid)}",
            )
        recipient_ids = sorted(payload.recipient_user_ids, key=str)

    note.sent_at = datetime.now(UTC)
    note.recipient_user_ids = [str(uid) for uid in recipient_ids] if recipient_ids else None

    if recipient_ids is not None:
        target_ids = recipient_ids
    else:
        all_students = await db.execute(
            select(User.id).where(User.tenant_id == ctx.tenant_id, User.role == "student")
        )
        target_ids = [row[0] for row in all_students.all()]

    notify(
        db,
        tenant_id=ctx.tenant_id,
        user_ids=target_ids,
        actor_id=ctx.user_id,
        message=f'Your teacher shared a note: "{note.title}"',
        kind="note_sent",
    )

    await db.flush()
    await db.refresh(note)
    return note


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_note(
    note_id: UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    _ensure_can_write(ctx)
    repo = TeacherNoteRepository(db, ctx)
    note = await repo.get_by_id(note_id)
    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found",
        )
    await db.delete(note)
