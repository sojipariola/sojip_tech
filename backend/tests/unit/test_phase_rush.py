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


# ─── Shuffled answer order ────────────────────────────────

def test_choice_order_is_a_stable_permutation_per_round():
    from app.core.phase_rush import choice_order

    a = choice_order("round-1", "idea-01", 4, "k")
    assert sorted(a) == [0, 1, 2, 3]
    assert choice_order("round-1", "idea-01", 4, "k") == a  # same round, same order
    orders = {tuple(choice_order(f"round-{i}", "idea-01", 4, "k")) for i in range(40)}
    assert len(orders) > 5, "rounds should not all share one order"


def test_correct_answer_moves_around_across_rounds():
    from app.core.game_questions import question_by_id
    from app.core.phase_rush import choice_order

    q = question_by_id("idea-01")
    positions = {choice_order(f"r{i}", "idea-01", 4, "k").index(q["correct_index"]) for i in range(60)}
    assert positions == {0, 1, 2, 3}


def test_scoring_maps_shown_positions_through_the_round_shuffle():
    from app.core.game_questions import question_by_id
    from app.core.phase_rush import choice_order

    q = question_by_id("idea-01")
    order = choice_order("abc", "idea-01", 4, "k")
    shown_correct = order.index(q["correct_index"])
    right = score_attempt(phase="idea", question_ids=["idea-01"], answers=[shown_correct],
                          duration_seconds=5, round_id="abc", key="k")
    assert right["correct_count"] == 1
    assert right["results"][0]["correct_index"] == shown_correct
    wrong_pick = (shown_correct + 1) % 4
    wrong = score_attempt(phase="idea", question_ids=["idea-01"], answers=[wrong_pick],
                          duration_seconds=5, round_id="abc", key="k")
    assert wrong["correct_count"] == 0 and wrong["results"][0]["chosen_index"] == wrong_pick


def test_out_of_range_answer_is_rejected():
    with pytest.raises(PhaseRushError):
        score_attempt(phase="idea", question_ids=["idea-01"], answers=[9], duration_seconds=5)


# ─── The question bank ────────────────────────────────────

def test_every_phase_has_a_full_round_of_questions():
    from app.api.v1.endpoints.games import MAX_QUESTIONS_PER_ROUND
    from app.core.game_questions import questions_for_phase
    from app.core.phases import PHASE_ORDER

    for phase in PHASE_ORDER:
        assert len(questions_for_phase(phase)) >= MAX_QUESTIONS_PER_ROUND, phase


def test_question_bank_is_well_formed():
    from app.core.game_questions import QUESTIONS
    from app.core.phases import PHASE_ORDER

    ids = [q["id"] for q in QUESTIONS]
    assert len(ids) == len(set(ids)), "question ids must be unique"
    for q in QUESTIONS:
        assert q["phase"] in PHASE_ORDER, q["id"]
        assert q["id"].startswith(q["phase"] + "-"), q["id"]
        assert len(q["choices"]) == 4 and len(set(q["choices"])) == 4, q["id"]
        assert 0 <= q["correct_index"] < len(q["choices"]), q["id"]
        assert q["prompt"].strip() and q["explanation"].strip(), q["id"]
