from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class LeanCanvas(BaseModel):
    """The four fields of the Lean Canvas for the Idea phase."""
    problem: str | None = None
    solution: str | None = None
    unique_value: str | None = None
    unfair_advantage: str | None = None


class ReviewQueueItem(BaseModel):
    """What a peer reviewer sees — deliberately narrow. Never the full
    project, never anything past the Idea-phase canvas."""
    project_id: UUID
    project_name: str
    project_slug: str
    owner_name: str
    validation_count: int
    canvas: LeanCanvas | None = None


class PushProjectRequest(BaseModel):
    """A teacher assigning a fresh project directly to one of their
    students. Tier defaults to the student's current skill_tier if not
    given explicitly."""
    student_id: UUID
    name: str = Field(..., min_length=2, max_length=255)
    description: str | None = Field(None, max_length=2000)
    tier: str | None = None


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: UUID
    name: str
    slug: str
    description: str | None
    current_phase: str
    tier: str
    owner_id: UUID
    # Populated only by endpoints that need it (teachers/admins browsing
    # every project in the tenant) — null when a student lists their own
    # projects, since "owned by you" tells them nothing new.
    owner_name: str | None = None
    github_repo: str | None = None


class ProjectDetailRead(ProjectRead):
    """
    Detail view of a project.

    Phase-specific content lives in Artifact rows, not on the project.
    The frontend loads the artifact it needs based on the current phase.
    """
    github_repo: str | None = None


class PhaseDataPatch(BaseModel):
    """
    Deprecated. Kept for backward compatibility with the old
    PATCH /projects/{id}/phase-data endpoint.

    New code should use PATCH /projects/{id}/artifacts/{kind}.
    """
    phase_data: dict
