"""
AI Planner endpoint.

Reads the project's Lean Canvas and asks the AI to propose a
starter task list. The proposed tasks are returned to the client,
not written to the database — the student reviews and accepts them.
"""
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_tenant_context, get_tenant_db
from app.api.v1.dependencies.project_access import load_project_or_404
from app.core.tenant_context import TenantContext
from app.repositories.artifact import ArtifactRepository
from app.workers.ai_tasks import propose_tasks_task

router = APIRouter()


class ProposedTask(BaseModel):
    id: str
    name: str
    description: str | None = None
    estimate_days: int = Field(default=1, ge=1, le=180)
    dependencies: list[str] = Field(default_factory=list)
    must_have: bool = False


class PlannerResponse(BaseModel):
    tasks: list[ProposedTask]
    reasoning: str
    model: str



@router.post(
    "/{project_id}/plan/ai-propose",
    status_code=status.HTTP_202_ACCEPTED,
)
async def propose_tasks(
    project_id: str,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    """
    Read the Lean Canvas and propose 5–8 starter tasks.

    The tasks are NOT persisted — the client receives them and can
    accept, edit, or discard each one via a separate endpoint.

    The AI call (up to 2048 tokens of output) runs in the background.
    Returns a job id immediately — poll GET /ai/jobs/{job_id} for the
    result, a PlannerResponse-shaped dict once the job's status is
    "done".
    """
    project = await load_project_or_404(project_id, ctx, db)

    artifact_repo = ArtifactRepository(db, ctx)
    artifact = await artifact_repo.get_current(project.id, "lean_canvas")
    if artifact is None or not artifact.data:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Complete the Lean Canvas before asking the AI to plan.",
        )

    task = propose_tasks_task.delay(
        tenant_id=str(ctx.tenant_id),
        user_id=str(ctx.user_id),
        role=ctx.role,
        skill_tier=ctx.skill_tier,
        project_id=str(project.id),
    )
    return {"job_id": task.id, "status": "pending"}


@router.post("/{project_id}/plan/ai-accept", status_code=201)
async def accept_proposed_tasks(
    project_id: str,
    tasks: list[ProposedTask],
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    """
    Accept some or all of the AI's proposed tasks.

    The client sends back the subset it wants. Tasks are appended
    to the current task graph.
    """
    project = await load_project_or_404(project_id, ctx, db)

    from app.schemas.plan import Task, TaskGraph

    artifact_repo = ArtifactRepository(db, ctx)
    artifact = await artifact_repo.get_current(project.id, "task_graph")
    if artifact is None:
        artifact = type(artifact_repo.model)(
            tenant_id=ctx.tenant_id,
            project_id=project.id,
            phase="plan",
            kind="task_graph",
            data={"tasks": [], "deadline": None, "budget_days": None},
            version=1,
            is_current=True,
        )
        db.add(artifact)
        await db.flush()

    graph = TaskGraph.model_validate(artifact.data or {})

    for t in tasks:
        graph.tasks.append(
            Task(
                id=__import__("uuid").UUID(t.id),
                name=t.name,
                description=t.description,
                estimate_days=t.estimate_days,
                dependencies=[],
                owner_id=None,
                must_have=t.must_have,
            )
        )

    artifact.data = graph.model_dump(mode="json")
    await db.flush()

    return {"status": "accepted", "count": len(tasks)}
