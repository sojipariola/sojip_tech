"""
Phase Rush game endpoints.

Scoring is always computed server-side from app.core.phase_rush — the
client sends question ids and chosen option indices, never a claimed
score, so there's nothing to trust on the way in except "which options
did this user pick."
"""
import random
import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.dependencies import get_tenant_context, get_tenant_db
from app.config import settings
from app.core.game_questions import questions_for_phase
from app.core.phase_rush import PhaseRushError, choice_order, score_attempt
from app.core.phases import PHASE_ORDER
from app.core.tenant_context import TenantContext
from app.repositories.game_score import GameScoreRepository
from app.schemas.game import (
    GameLeaderboardEntry,
    PhaseRushQuestionPublic,
    PhaseRushSubmitRequest,
    PhaseRushSubmitResponse,
)

router = APIRouter()

MAX_QUESTIONS_PER_ROUND = 5


def _require_valid_phase(phase: str) -> None:
    if phase not in PHASE_ORDER:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown phase '{phase}'. Must be one of: {', '.join(PHASE_ORDER)}",
        )


@router.get(
    "/phase-rush/{phase}/questions",
    response_model=list[PhaseRushQuestionPublic],
)
async def get_phase_rush_questions(
    phase: str,
    ctx: TenantContext = Depends(get_tenant_context),
):
    """
    Return a randomized round of questions for a phase, with answers
    stripped out. `ctx` is required (auth-gated) even though it isn't
    used for filtering — Phase Rush is a learning tool for signed-in
    students, not a public quiz.
    """
    _require_valid_phase(phase)
    pool = questions_for_phase(phase)
    if not pool:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No questions available yet for phase '{phase}'",
        )
    round_size = min(MAX_QUESTIONS_PER_ROUND, len(pool))
    chosen = random.sample(pool, round_size)
    round_id = secrets.token_urlsafe(12)
    out = []
    for q in chosen:
        order = choice_order(round_id, q["id"], len(q["choices"]), settings.secret_key)
        out.append(PhaseRushQuestionPublic(
            id=q["id"], prompt=q["prompt"], choices=[q["choices"][i] for i in order],
            round_id=round_id,
        ))
    return out


@router.post(
    "/phase-rush/{phase}/submit",
    response_model=PhaseRushSubmitResponse,
)
async def submit_phase_rush(
    phase: str,
    payload: PhaseRushSubmitRequest,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    _require_valid_phase(phase)

    try:
        outcome = score_attempt(
            phase=phase,
            question_ids=payload.question_ids,
            answers=payload.answers,
            duration_seconds=payload.duration_seconds,
            round_id=payload.round_id,
            key=settings.secret_key,
        )
    except PhaseRushError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)
        ) from e

    repo = GameScoreRepository(db, ctx)
    record = await repo.create(
        user_id=ctx.user_id,
        game="phase_rush",
        phase=phase,
        correct_count=outcome["correct_count"],
        total_questions=outcome["total_questions"],
        duration_seconds=payload.duration_seconds,
        score=outcome["score"],
    )
    await db.refresh(record)

    return PhaseRushSubmitResponse(
        id=record.id,
        phase=phase,
        correct_count=outcome["correct_count"],
        total_questions=outcome["total_questions"],
        score=outcome["score"],
        duration_seconds=payload.duration_seconds,
        results=outcome["results"],
        created_at=record.created_at,
    )


@router.get("/leaderboard", response_model=list[GameLeaderboardEntry])
async def get_leaderboard(
    phase: str | None = None,
    limit: int = 10,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_tenant_db),
):
    """Top scores for this tenant, optionally filtered to one phase."""
    if phase is not None:
        _require_valid_phase(phase)
    limit = max(1, min(limit, 50))

    repo = GameScoreRepository(db, ctx)
    rows = await repo.leaderboard(phase=phase, limit=limit)
    return [
        GameLeaderboardEntry(
            user_id=row.user_id,
            user_name=row.user.full_name,
            phase=row.phase,
            score=row.score,
            correct_count=row.correct_count,
            total_questions=row.total_questions,
            duration_seconds=row.duration_seconds,
            created_at=row.created_at,
        )
        for row in rows
    ]
