"""
Scoring logic for the Phase Rush game.

Kept separate from the endpoint (same pattern as idea_gate.py and
blueprint_lint.py) so it's unit-testable without spinning up a DB or an
HTTP client. The endpoint is responsible for looking up questions by id,
persisting the result, and auth/tenant scoping — this module only scores
an already-resolved attempt.
"""
import hashlib
import hmac
import random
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


def choice_order(round_id: str, question_id: str, n: int, key: str) -> list[int]:
    """The order a round shows a question's choices in: shown position -> bank index.

    Without this the bank's own order leaks the answer (most correct answers
    were the second choice). It's derived, not stored: the same round id gives
    the same order at submit time, and the key keeps it unguessable.
    """
    seed = hmac.new(key.encode(), f"{round_id}:{question_id}".encode(), hashlib.sha256).digest()
    order = list(range(n))
    random.Random(seed).shuffle(order)
    return order


def score_attempt(
    phase: str,
    question_ids: list[str],
    answers: list[int],
    duration_seconds: int,
    round_id: str | None = None,
    key: str = "",
) -> PhaseRushResult:
    """Score a round. `answers` are the positions the player picked as shown;
    with a `round_id` they're mapped back through that round's shuffle, and
    `correct_index` in the results is given in the same shown order."""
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

        n = len(question["choices"])
        if not 0 <= chosen_index < n:
            raise PhaseRushError(f"Answer {chosen_index} is out of range for {q_id}")
        order = choice_order(round_id, q_id, n, key) if round_id else list(range(n))
        shown_correct = order.index(question["correct_index"])
        is_correct = chosen_index == shown_correct
        if is_correct:
            correct_count += 1

        results.append(
            {
                "question_id": q_id,
                "correct": is_correct,
                "correct_index": shown_correct,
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
