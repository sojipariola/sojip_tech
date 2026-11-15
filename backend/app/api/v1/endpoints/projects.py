"""
Project CRUD endpoints.

Transaction pattern: `get_tenant_db` commits on success. Endpoints
only call `flush()` when they need a generated ID before returning.
"""
import re
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_tenant_context, get_tenant_db
from app.api.v1.dependencies.plan import PlanContext, require_plan
from app.api.v1.dependencies.project_access import load_project_or_404
from app.core.tenant_context import TenantContext
from app.models.artifact import Artifact
from app.models.deployment import Deployment
from app.models.gate_evaluation import GateEvaluation
from app.models.project import Project
from app.models.release import Release
from app.models.user import User
from app.models.validation import PeerValidation
from app.repositories.artifact import ArtifactRepository
from app.repositories.project import ProjectRepository
from app.schemas.project import (
    LeanCanvas,
    ProjectDetailRead,
    ProjectRead,
    PushProjectRequest,
    ReviewQueueItem,
)
from app.services.dossier_service import build_dossier
from app.services.pdf_service import PdfGenerationError, render_markdown_to_pdf

router = APIRouter()


async def _count_projects(db, ctx):
    """Count the tenant's existing projects for the plan gate."""
    from sqlalchemy import func, select

    from app.models.project import Project
    stmt = (
        select(func.count())
        .select_from(Project)
        .where(Project.tenant_id == ctx.tenant_id)
    )
    return int((await db.execute(stmt)).scalar_one())


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=3, max_length=255)
    description: str | None = Field(None, max_length=2000)


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:150]


STAFF_ROLES = {"teacher", "admin"}


@router.get("", response_model=list[ProjectRead])
async def list_projects(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    """
    Students see only their own projects — classmates' work is private
    by default. Teachers and admins see every project in the tenant,
    since reviewing student work is their actual role.

    A student who needs to see another student's Idea-phase canvas for
    peer validation uses GET /projects/review-queue instead, which
    exposes only what validation needs — never the full project.
    """
    repo = ProjectRepository(db, ctx)
    if ctx.role in STAFF_ROLES:
        projects = await repo.list_all()
        owner_ids = {p.owner_id for p in projects}
        if owner_ids:
            owners_result = await db.execute(select(User).where(User.id.in_(owner_ids)))
            owner_names = {u.id: u.full_name for u in owners_result.scalars().all()}
        else:
            owner_names = {}
        return [
            ProjectRead(
                **ProjectRead.model_validate(p).model_dump(exclude={"owner_name"}),
                owner_name=owner_names.get(p.owner_id),
            )
            for p in projects
        ]
    return await repo.list_by_owner(ctx.user_id)


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
async def create_project(
    payload: ProjectCreate,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
    _plan: PlanContext = Depends(
        require_plan("projects", check_count=_count_projects)
    ),
):
    repo = ProjectRepository(db, ctx)
    slug = _slugify(payload.name)
    if await repo.slug_exists(slug):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A project with slug '{slug}' already exists in this tenant",
        )
    project = await repo.create(
        owner_id=ctx.user_id,
        name=payload.name,
        slug=slug,
        description=payload.description,
        current_phase="idea",
        tier=ctx.skill_tier,
    )
    await db.flush()

    # Seed an empty Lean Canvas so the Idea page always has something
    # to load. Without this, GET /projects/{id}/artifacts/lean_canvas
    # returns 404 on a fresh project.
    db.add(Artifact(
        tenant_id=ctx.tenant_id,
        project_id=project.id,
        phase="idea",
        kind="lean_canvas",
        data={
            "problem": "",
            "solution": "",
            "unique_value": "",
            "unfair_advantage": "",
        },
        version=1,
        is_current=True,
    ))
    await db.flush()

    return project


@router.post("/push", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
async def push_project_to_student(
    payload: PushProjectRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
    _plan: PlanContext = Depends(
        require_plan("projects", check_count=_count_projects)
    ),
):
    """
    A teacher/admin assigns a fresh project directly to one of their
    students — same empty-canvas starting point as a student creating
    their own project, just teacher-initiated. Counts against the same
    tenant-wide project limit as any other project.
    """
    if ctx.role not in STAFF_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only teachers and admins can push a project to a student",
        )

    student = (
        await db.execute(select(User).where(User.id == payload.student_id))
    ).scalar_one_or_none()
    if student is None or student.tenant_id != ctx.tenant_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found")
    if student.role != "student":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Projects can only be pushed to users with the 'student' role",
        )

    repo = ProjectRepository(db, ctx)
    slug = _slugify(payload.name)
    if await repo.slug_exists(slug):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A project with slug '{slug}' already exists in this tenant",
        )

    project = await repo.create(
        owner_id=student.id,
        name=payload.name,
        slug=slug,
        description=payload.description,
        current_phase="idea",
        tier=payload.tier or student.skill_tier,
    )
    await db.flush()

    db.add(Artifact(
        tenant_id=ctx.tenant_id,
        project_id=project.id,
        phase="idea",
        kind="lean_canvas",
        data={
            "problem": "",
            "solution": "",
            "unique_value": "",
            "unfair_advantage": "",
        },
        version=1,
        is_current=True,
    ))
    await db.flush()

    return project


def _ensure_can_view(project, ctx: TenantContext) -> None:
    """A project is visible to its owner and to teachers/admins only.
    Returns the same 404 a nonexistent project would — a student probing
    for other students' project IDs learns nothing from the response."""
    if project.owner_id != ctx.user_id and ctx.role not in STAFF_ROLES:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")


@router.get("/review-queue", response_model=list[ReviewQueueItem])
async def get_review_queue(
    limit: int = 10,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    """
    The only sanctioned way a student discovers another student's
    project now that full project listing/viewing is owner-only:
    Idea-phase projects, not the caller's own, that still need peer
    validation. Deliberately narrow — returns only what validating
    an idea actually requires (the canvas), never the full project,
    never later-phase data.
    """
    limit = max(1, min(limit, 50))

    candidates_result = await db.execute(
        select(Project)
        .where(
            Project.tenant_id == ctx.tenant_id,
            Project.current_phase == "idea",
            Project.owner_id != ctx.user_id,
        )
        .order_by(Project.created_at.asc())
    )
    candidates = list(candidates_result.scalars().all())
    if not candidates:
        return []

    candidate_ids = [p.id for p in candidates]

    # One query for validation counts per project, one for "have I already
    # validated this" — both cheap, both far better than N+1 per candidate.
    counts_result = await db.execute(
        select(PeerValidation.project_id, func.count())
        .where(
            PeerValidation.tenant_id == ctx.tenant_id,
            PeerValidation.project_id.in_(candidate_ids),
            PeerValidation.phase == "idea",
        )
        .group_by(PeerValidation.project_id)
    )
    counts_by_project = dict(counts_result.all())

    mine_result = await db.execute(
        select(PeerValidation.project_id).where(
            PeerValidation.tenant_id == ctx.tenant_id,
            PeerValidation.project_id.in_(candidate_ids),
            PeerValidation.validator_id == ctx.user_id,
            PeerValidation.phase == "idea",
        )
    )
    already_validated = {row[0] for row in mine_result.all()}

    artifact_repo = ArtifactRepository(db, ctx)
    owner_ids = {p.owner_id for p in candidates}
    owners_result = await db.execute(select(User).where(User.id.in_(owner_ids)))
    owner_names = {u.id: u.full_name for u in owners_result.scalars().all()}

    items: list[ReviewQueueItem] = []
    for project in candidates:
        if project.id in already_validated:
            continue
        validation_count = counts_by_project.get(project.id, 0)
        if validation_count >= 3:
            continue
        canvas_artifact = await artifact_repo.get_current(project.id, "lean_canvas")
        items.append(ReviewQueueItem(
            project_id=project.id,
            project_name=project.name,
            project_slug=project.slug,
            owner_name=owner_names.get(project.owner_id, "A classmate"),
            validation_count=validation_count,
            canvas=LeanCanvas(**canvas_artifact.data) if canvas_artifact else None,
        ))
        if len(items) >= limit:
            break

    return items


@router.get("/{project_id}", response_model=ProjectDetailRead)
async def get_project(
    project_id: UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    repo = ProjectRepository(db, ctx)
    project = await repo.get_by_id(project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )
    _ensure_can_view(project, ctx)
    return project


DOSSIER_ARTIFACT_KINDS = ["lean_canvas", "task_graph", "system_diagram", "retrospective"]


@router.get("/{project_id}/dossier.pdf")
async def download_project_dossier(
    project_id: UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    """A portable PDF summary of a project's whole journey — canvas,
    plan, blueprint, deployments, releases, retrospective, gate history.
    Only ever formats data the project already has; nothing here is
    generated or invented."""
    repo = ProjectRepository(db, ctx)
    project = await repo.get_by_id(project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    _ensure_can_view(project, ctx)

    artifact_repo = ArtifactRepository(db, ctx)
    artifacts_by_kind: dict[str, Artifact] = {}
    for kind in DOSSIER_ARTIFACT_KINDS:
        artifact = await artifact_repo.get_current(project_id, kind)
        if artifact is not None:
            artifacts_by_kind[kind] = artifact

    deployments_result = await db.execute(
        select(Deployment)
        .where(Deployment.tenant_id == ctx.tenant_id, Deployment.project_id == project_id)
        .order_by(Deployment.created_at.desc())
    )
    deployments = list(deployments_result.scalars().all())

    releases_result = await db.execute(
        select(Release)
        .where(Release.tenant_id == ctx.tenant_id, Release.project_id == project_id)
        .order_by(Release.created_at.desc())
    )
    releases = list(releases_result.scalars().all())

    gates_result = await db.execute(
        select(GateEvaluation)
        .where(GateEvaluation.tenant_id == ctx.tenant_id, GateEvaluation.project_id == project_id)
        .order_by(GateEvaluation.created_at.desc())
    )
    gates = list(gates_result.scalars().all())

    title, subtitle, body, sections = build_dossier(
        project, artifacts_by_kind, deployments, releases, gates
    )

    try:
        pdf_bytes = render_markdown_to_pdf(
            title=title, body_markdown=body, subtitle=subtitle, sections=sections,
        )
    except PdfGenerationError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Couldn't generate the dossier right now: {e}",
        ) from e

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{project.slug}-dossier.pdf"'},
    )


# ─────────────────────────────────────────────────────────
# Project deletion — high-caution endpoint.
#
# This endpoint has THREE independent guards:
#   1. Only the project owner or an admin can call it.
#   2. The request body must contain `confirm_slug` matching the
#      project's actual slug. A client can't delete by accident.
#   3. If the project has any current artifact with non-empty data,
#      the caller must ALSO pass `force=true`. This protects live work.
# ─────────────────────────────────────────────────────────

from pydantic import BaseModel as _BaseModel  # noqa: E402


class DeleteProjectRequest(_BaseModel):
    confirm_slug: str
    force: bool = False


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: UUID,
    payload: DeleteProjectRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    """
    Delete a project and everything attached to it.

    The request body must contain `confirm_slug` equal to the project's
    slug. This is the guard against accidental deletion — a client can
    never fire this from a stray click.

    If the project has non-empty work in progress, the caller must also
    pass `force=true`.
    """
    repo = ProjectRepository(db, ctx)
    project = await repo.get_by_id(project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Project not found",
        )

    # Guard 1: permission
    is_owner = project.owner_id == ctx.user_id
    is_admin = ctx.role == "admin"
    if not (is_owner or is_admin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the project owner or an admin can delete this project",
        )

    # Guard 2: confirmation phrase
    if payload.confirm_slug.strip() != project.slug:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Confirmation slug does not match. "
                f"Expected '{project.slug}'."
            ),
        )

    # Guard 3: work-in-progress check
    has_content = False
    if not payload.force:
        from sqlalchemy import select as _select

        from app.models.artifact import Artifact

        stmt = (
            _select(Artifact)
            .where(
                Artifact.tenant_id == ctx.tenant_id,
                Artifact.project_id == project_id,
                Artifact.is_current.is_(True),
            )
        )
        artifacts = list((await db.execute(stmt)).scalars().all())

        for a in artifacts:
            data = a.data or {}
            if a.kind == "lean_canvas":
                # Any non-empty field counts as content
                for v in data.values():
                    if isinstance(v, str) and v.strip():
                        has_content = True
                        break
            elif a.kind == "task_graph":
                if data.get("tasks"):
                    has_content = True
            elif a.kind == "system_diagram":
                if data.get("nodes") or data.get("edges"):
                    has_content = True
            if has_content:
                break

    if has_content and not payload.force:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error": "project_has_content",
                "message": (
                    "This project has work in progress. Pass force=true "
                    "to confirm deletion of all its artifacts."
                ),
            },
        )

    # Everything checks out — delete. Cascade rules on the FKs remove
    # artifacts, remarks, peer validations, scaffold jobs, releases,
    # and deployments in one shot.
    await db.delete(project)
    await db.flush()
    return None


@router.post("/{project_id}/notify-viewed", status_code=status.HTTP_204_NO_CONTENT)
async def notify_owner_viewed(
    project_id: UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    """
    Called by the frontend right before a teacher/admin opens a
    student's project from the Students page drill-down — lets the
    student know their work was looked at, rather than a teacher
    silently reading or editing it with no visibility to the owner.

    A no-op (still 204) when the caller is the project's own owner —
    opening your own project never needs to notify yourself — so the
    frontend can call this unconditionally without checking who owns
    what first.
    """
    from app.services.notification_service import notify

    project = await load_project_or_404(project_id, ctx, db)

    if project.owner_id == ctx.user_id:
        return None

    notify(
        db,
        tenant_id=ctx.tenant_id,
        user_ids=[project.owner_id],
        actor_id=ctx.user_id,
        message=f'Your teacher opened your project "{project.name}"',
        kind="project_viewed",
        link=f"/projects/{project.slug}/{project.current_phase}",
    )
    await db.flush()
    return None
