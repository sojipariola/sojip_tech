"""
Maintenance phase endpoints.

Manages the retrospective artifact — the terminal reflection that
closes a project. Additional maintenance capabilities (releases,
issues, analytics, handoff) arrive in later sub-deliveries.
"""
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_tenant_context, get_tenant_db
from app.api.v1.dependencies.project_access import load_project_or_404
from app.core.tenant_context import TenantContext
from app.models.artifact import Artifact
from app.repositories.artifact import ArtifactRepository
from app.schemas.retrospective import (
    MIN_WORDS,
    RetrospectiveContent,
    RetrospectiveDocument,
    RetrospectivePatch,
    RetrospectiveRead,
    RetrospectiveWordCount,
)
from app.workers.ai_tasks import critique_retrospective_task

router = APIRouter()

KIND = "retrospective"

PROMPT_PATH = (
    Path(__file__).parent.parent.parent.parent
    / "prompts"
    / "retrospective_critique.txt"
)


# ─── Helpers ─────────────────────────────────────────────


async def _load_or_create(project_id: UUID, ctx: TenantContext, db: AsyncSession) -> Artifact:
    repo = ArtifactRepository(db, ctx)
    artifact = await repo.get_current(project_id, KIND)
    if artifact is not None:
        return artifact

    artifact = Artifact(
        tenant_id=ctx.tenant_id,
        project_id=project_id,
        phase="maintenance",
        kind=KIND,
        data=RetrospectiveDocument().model_dump(mode="json"),
        version=1,
        is_current=True,
    )
    db.add(artifact)
    await db.flush()
    return artifact


def _parse(artifact: Artifact) -> RetrospectiveDocument:
    try:
        return RetrospectiveDocument.model_validate(artifact.data or {})
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Malformed retrospective: " + str(e),
        )


def _word_count(content: RetrospectiveContent) -> int:
    """Count words across all three prompts."""
    parts = [content.surprise, content.differently, content.lesson]
    total = 0
    for p in parts:
        if p:
            total += len(p.split())
    return total


# ─── Endpoints ───────────────────────────────────────────

@router.get("/{project_id}/maintenance", response_model=RetrospectiveRead)
async def get_retrospective(
    project_id: UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    await load_project_or_404(project_id, ctx, db)
    artifact = await _load_or_create(project_id, ctx, db)
    return artifact


@router.patch("/{project_id}/maintenance", response_model=RetrospectiveRead)
async def patch_retrospective(
    project_id: UUID,
    payload: RetrospectivePatch,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    await load_project_or_404(project_id, ctx, db)
    artifact = await _load_or_create(project_id, ctx, db)

    doc = _parse(artifact)
    if payload.surprise is not None:
        doc.content.surprise = payload.surprise
    if payload.differently is not None:
        doc.content.differently = payload.differently
    if payload.lesson is not None:
        doc.content.lesson = payload.lesson

    artifact.data = doc.model_dump(mode="json")
    await db.flush()
    await db.refresh(artifact)
    return artifact


@router.get(
    "/{project_id}/maintenance/word-count",
    response_model=RetrospectiveWordCount,
)
async def get_word_count(
    project_id: UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    await load_project_or_404(project_id, ctx, db)
    artifact = await _load_or_create(project_id, ctx, db)
    doc = _parse(artifact)
    wc = _word_count(doc.content)
    return RetrospectiveWordCount(
        total_words=wc,
        min_words=MIN_WORDS,
        passes_gate=wc >= MIN_WORDS,
    )


@router.post(
    "/{project_id}/maintenance/critique",
    status_code=status.HTTP_202_ACCEPTED,
)
async def critique_retrospective(
    project_id: UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    """
    Ask the AI to critique the retrospective.

    The AI call can take a while, so this doesn't wait for it: it runs
    in a background worker and is written back onto the retrospective
    artifact once done. Returns a job id immediately — poll
    GET /ai/jobs/{job_id} for the result, a CritiqueResponse-shaped
    dict once the job's status is "done".
    """
    await load_project_or_404(project_id, ctx, db)
    artifact = await _load_or_create(project_id, ctx, db)
    doc = _parse(artifact)

    wc = _word_count(doc.content)
    if wc < MIN_WORDS:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Retrospective must be at least "
                + str(MIN_WORDS)
                + " words. Currently "
                + str(wc)
                + "."
            ),
        )

    if not PROMPT_PATH.exists():
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Retrospective prompt missing",
        )

    task = critique_retrospective_task.delay(
        tenant_id=str(ctx.tenant_id),
        artifact_id=str(artifact.id),
    )
    return {"job_id": task.id, "status": "pending"}
