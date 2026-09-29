from uuid import UUID

from pydantic import BaseModel, ConfigDict


class StudentSummary(BaseModel):
    """A row in a teacher's student list — enough to decide who to push
    a project to, not a full profile."""
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: UUID
    full_name: str
    email: str
    skill_tier: str
    project_count: int
