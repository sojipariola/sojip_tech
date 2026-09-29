"""
Scoring logic for the Phase Rush game.

Kept separate from the endpoint (same pattern as idea_gate.py and
blueprint_lint.py) so it's unit-testable without spinning up a DB or an
HTTP client. The endpoint is responsible for looking up questions by id,
persisting the result, and auth/tenant scoping — this module only scores
an already-resolved attempt.
"""
from typing import TypedDict

from app.core.game_questions import Question, question_by_id

# Speed matters, but not at the expense of correctness: a fast wrong
# answer scores less than a slow right one.
POINTS_PER_CORRECT = 100
# Every second over this per-question budget shaves a point, down to 0.
SECONDS_PER_QUESTION_PAR = 15
TIME_PENALTY_PER_SECOND = 2


class QuestionResult(TypedDict):
    question_id: str
    correct: bool
    correct_index: int
    chosen_index: int
    explanation: str


class PhaseRushResult(TypedDict):
    correct_count: int
    total_questions: int
    score: int
    results: list[QuestionResult]


class PhaseRushError(ValueError):
    """Raised when a submission references questions that don't exist
    or don't belong to the claimed phase — this is either a stale
    question set or a malformed/tampered request, never a normal
    gameplay outcome."""


def score_attempt(
    phase: str,
    question_ids: list[str],
    answers: list[int],
    duration_seconds: int,
) -> PhaseRushResult:
    if len(question_ids) != len(answers):
        raise PhaseRushError(
            f"Got {len(question_ids)} question ids but {len(answers)} answers"
        )
    if not question_ids:
        raise PhaseRushError("Submission has no questions")
    if duration_seconds < 0:
        raise PhaseRushError("duration_seconds cannot be negative")

    results: list[QuestionResult] = []
    correct_count = 0

    for q_id, chosen_index in zip(question_ids, answers):
        question: Question | None = question_by_id(q_id)
        if question is None:
            raise PhaseRushError(f"Unknown question id: {q_id}")
        if question["phase"] != phase:
            raise PhaseRushError(
                f"Question {q_id} belongs to phase '{question['phase']}', "
                f"not '{phase}'"
            )

        is_correct = chosen_index == question["correct_index"]
        if is_correct:
            correct_count += 1

        results.append(
            {
                "question_id": q_id,
                "correct": is_correct,
                "correct_index": question["correct_index"],
                "chosen_index": chosen_index,
                "explanation": question["explanation"],
            }
        )

    total = len(question_ids)
    par_seconds = total * SECONDS_PER_QUESTION_PAR
    overage = max(0, duration_seconds - par_seconds)
    time_penalty = min(
        overage * TIME_PENALTY_PER_SECOND, correct_count * POINTS_PER_CORRECT
    )
    score = max(0, correct_count * POINTS_PER_CORRECT - time_penalty)

    return {
        "correct_count": correct_count,
        "total_questions": total,
        "score": score,
        "results": results,
    }
