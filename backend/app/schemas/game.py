from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class PhaseRushQuestionPublic(BaseModel):
    """What the client sees before answering — no correct_index."""
    id: str
    prompt: str
    choices: list[str]
    # The round these choices were shuffled for; send it back on submit.
    round_id: str | None = None


class PhaseRushSubmitRequest(BaseModel):
    question_ids: list[str] = Field(..., min_length=1, max_length=20)
    answers: list[int] = Field(..., min_length=1, max_length=20)
    duration_seconds: int = Field(..., ge=0, le=3600)
    round_id: str | None = Field(default=None, max_length=64)


class PhaseRushQuestionResult(BaseModel):
    question_id: str
    correct: bool
    correct_index: int
    chosen_index: int
    explanation: str


class PhaseRushSubmitResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    phase: str
    correct_count: int
    total_questions: int
    score: int
    duration_seconds: int
    results: list[PhaseRushQuestionResult]
    created_at: datetime


class GameLeaderboardEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: UUID
    user_name: str
    phase: str
    score: int
    correct_count: int
    total_questions: int
    duration_seconds: int
    created_at: datetime
