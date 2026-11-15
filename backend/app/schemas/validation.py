from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ValidationCreate(BaseModel):
    comment: str | None = Field(None, max_length=500)


class ValidationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="ignore")

    id: UUID
    project_id: UUID
    validator_id: UUID
    comment: str | None
    phase: str


class GateCheckResult(BaseModel):
    """Result of a phase gate validation."""
    gate: str
    passed: bool
    reason: str
    missing: list[str] = Field(default_factory=list)
    ai_feedback: str | None = None
    # Set only for gates where ai_feedback is purely decorative (doesn't
    # affect `passed`) and was too slow to wait for: the rest of this
    # result is already final, but poll GET /ai/jobs/{this} to fill in
    # ai_feedback once it's ready, rather than waiting for it here.
    ai_feedback_job_id: str | None = None
