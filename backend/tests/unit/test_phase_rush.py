"""Unit tests for app.core.phase_rush — the Phase Rush scoring logic."""
import pytest

from app.core.phase_rush import PhaseRushError, score_attempt

pytestmark = pytest.mark.unit


def test_all_correct_full_score_within_par():
    # idea-01 correct=1, idea-02 correct=2 — both answered correctly,
    # well within the 15s/question par.
    result = score_attempt(
        phase="idea",
        question_ids=["idea-01", "idea-02"],
        answers=[1, 2],
        duration_seconds=10,
    )
    assert result["correct_count"] == 2
    assert result["total_questions"] == 2
    assert result["score"] == 200
    assert all(r["correct"] for r in result["results"])


def test_partial_correct_scores_only_for_right_answers():
    result = score_attempt(
        phase="idea",
        question_ids=["idea-01", "idea-02"],
        answers=[1, 0],  # second is wrong
        duration_seconds=5,
    )
    assert result["correct_count"] == 1
    assert result["score"] == 100
    assert result["results"][0]["correct"] is True
    assert result["results"][1]["correct"] is False
    assert result["results"][1]["correct_index"] == 2  # revealed after submit


def test_slow_attempt_incurs_time_penalty():
    fast = score_attempt(
        phase="idea", question_ids=["idea-01"], answers=[1], duration_seconds=5
    )
    slow = score_attempt(
        phase="idea", question_ids=["idea-01"], answers=[1], duration_seconds=100
    )
    assert slow["score"] < fast["score"]


def test_score_never_goes_negative():
    result = score_attempt(
        phase="idea",
        question_ids=["idea-01"],
        answers=[1],
        duration_seconds=100_000,
    )
    assert result["score"] == 0


def test_mismatched_lengths_raise():
    with pytest.raises(PhaseRushError):
        score_attempt(
            phase="idea",
            question_ids=["idea-01", "idea-02"],
            answers=[1],
            duration_seconds=10,
        )


def test_empty_submission_raises():
    with pytest.raises(PhaseRushError):
        score_attempt(phase="idea", question_ids=[], answers=[], duration_seconds=0)


def test_unknown_question_id_raises():
    with pytest.raises(PhaseRushError):
        score_attempt(
            phase="idea",
            question_ids=["idea-does-not-exist"],
            answers=[0],
            duration_seconds=5,
        )


def test_question_from_wrong_phase_raises():
    # idea-01 belongs to "idea", not "blueprint" — this should never
    # happen from the real UI, but a tampered request could try it.
    with pytest.raises(PhaseRushError):
        score_attempt(
            phase="blueprint",
            question_ids=["idea-01"],
            answers=[1],
            duration_seconds=5,
        )


def test_negative_duration_raises():
    with pytest.raises(PhaseRushError):
        score_attempt(
            phase="idea", question_ids=["idea-01"], answers=[1], duration_seconds=-1
        )
