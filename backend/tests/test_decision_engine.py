"""Unit tests for the deterministic screening Decision Engine (SPEC 7.6).

The aggregation is pure code, not an agent: equal-weight averaging of the
two screening agents, a configurable hard gate on missing must-haves, and a
confidence derived from inter-agent agreement (SPEC decisions 10, section 11).
"""
from app.domain.screening import (
    RECOMMEND_CONTINUE,
    RECOMMEND_REJECT,
    SCORE_MAX,
    SCORE_MIN,
    AgentScreening,
)
from app.services.decision_engine import (
    DECIDED_AUTO,
    DECIDED_PENDING,
    OUTCOME_ACCEPTED,
    OUTCOME_BORDERLINE,
    OUTCOME_REJECTED,
    aggregate_final,
    aggregate_screening,
)


def _agent(agent: str, score: float, missing_must: list[str] | None = None) -> AgentScreening:
    return AgentScreening(
        agent=agent,
        score=score,
        strengths=[],
        weaknesses=[],
        gaps=[],
        missing_must=missing_must or [],
        risks=[],
        reason_codes=[],
        recommendation=RECOMMEND_CONTINUE,
        explanation="",
        confidence=1.0,
        quotes=[],
    )


def _blueprint(
    pass_threshold: float = 3.0,
    hard_gate_blocks_interview: bool = True,
) -> dict:
    return {
        "thresholds": {
            "pass_threshold": pass_threshold,
            "strong_threshold": 4.0,
            "hard_gate_blocks_interview": hard_gate_blocks_interview,
        }
    }


def test_total_score_is_equal_weight_average():
    hr = _agent("hr", 4.0)
    senior = _agent("senior", 2.0)
    result = aggregate_screening(hr, senior, _blueprint())
    assert result["total_score"] == 3.0


def test_hard_gate_fails_when_missing_must_and_flag_on():
    hr = _agent("hr", 5.0, missing_must=["Python"])
    senior = _agent("senior", 5.0)
    result = aggregate_screening(hr, senior, _blueprint(hard_gate_blocks_interview=True))
    assert result["hard_gate_failed"] is True
    assert result["recommendation"] == RECOMMEND_REJECT


def test_hard_gate_uses_union_of_both_agents():
    hr = _agent("hr", 5.0)
    senior = _agent("senior", 5.0, missing_must=["5y experience"])
    result = aggregate_screening(hr, senior, _blueprint(hard_gate_blocks_interview=True))
    assert result["hard_gate_failed"] is True


def test_hard_gate_off_does_not_fail_even_with_missing_must():
    hr = _agent("hr", 5.0, missing_must=["Python"])
    senior = _agent("senior", 5.0)
    result = aggregate_screening(hr, senior, _blueprint(hard_gate_blocks_interview=False))
    assert result["hard_gate_failed"] is False
    assert result["recommendation"] == RECOMMEND_CONTINUE


def test_no_missing_must_does_not_trip_hard_gate():
    hr = _agent("hr", 5.0)
    senior = _agent("senior", 5.0)
    result = aggregate_screening(hr, senior, _blueprint())
    assert result["hard_gate_failed"] is False


def test_confidence_is_one_at_full_agreement():
    hr = _agent("hr", 3.5)
    senior = _agent("senior", 3.5)
    result = aggregate_screening(hr, senior, _blueprint())
    assert result["confidence"] == 1.0


def test_confidence_is_zero_at_max_disagreement():
    hr = _agent("hr", SCORE_MAX)
    senior = _agent("senior", SCORE_MIN)
    result = aggregate_screening(hr, senior, _blueprint())
    assert result["confidence"] == 0.0


def test_recommendation_continue_at_or_above_pass_threshold():
    hr = _agent("hr", 3.0)
    senior = _agent("senior", 3.0)
    result = aggregate_screening(hr, senior, _blueprint(pass_threshold=3.0))
    assert result["recommendation"] == RECOMMEND_CONTINUE


def test_recommendation_reject_below_pass_threshold():
    hr = _agent("hr", 2.0)
    senior = _agent("senior", 2.0)
    result = aggregate_screening(hr, senior, _blueprint(pass_threshold=3.0))
    assert result["recommendation"] == RECOMMEND_REJECT


def test_hard_gate_overrides_a_passing_score():
    hr = _agent("hr", 5.0, missing_must=["Python"])
    senior = _agent("senior", 5.0)
    result = aggregate_screening(hr, senior, _blueprint(pass_threshold=3.0))
    assert result["total_score"] == 5.0
    assert result["recommendation"] == RECOMMEND_REJECT


# --- final decision aggregation (SPEC 7.6 step 4-7) ---

_WEIGHTS = {"screening": 20, "first": 40, "executive": 40}
_THRESHOLDS = {"pass_threshold": 3.0, "strong_threshold": 4.0}


def test_final_weighted_mean_uses_stage_weights():
    scores = {"screening": 5.0, "first": 1.0, "executive": 1.0}
    result = aggregate_final(scores, {}, _WEIGHTS, _THRESHOLDS)
    # (5*20 + 1*40 + 1*40) / 100 = 1.8
    assert result["final_score"] == 1.8


def test_final_strong_is_auto_accepted():
    scores = {"screening": 4.5, "first": 4.5, "executive": 4.5}
    result = aggregate_final(scores, {}, _WEIGHTS, _THRESHOLDS)
    assert result["outcome"] == OUTCOME_ACCEPTED
    assert result["decided_by"] == DECIDED_AUTO


def test_final_below_pass_is_auto_rejected():
    scores = {"screening": 2.0, "first": 2.0, "executive": 2.0}
    result = aggregate_final(scores, {}, _WEIGHTS, _THRESHOLDS)
    assert result["outcome"] == OUTCOME_REJECTED
    assert result["decided_by"] == DECIDED_AUTO


def test_final_between_pass_and_strong_is_borderline_to_human():
    scores = {"screening": 3.5, "first": 3.5, "executive": 3.5}
    result = aggregate_final(scores, {}, _WEIGHTS, _THRESHOLDS)
    assert result["outcome"] == OUTCOME_BORDERLINE
    assert result["decided_by"] == DECIDED_PENDING


def test_final_exact_strong_threshold_accepts():
    scores = {"screening": 4.0, "first": 4.0, "executive": 4.0}
    assert aggregate_final(scores, {}, _WEIGHTS, _THRESHOLDS)["outcome"] == OUTCOME_ACCEPTED


def test_final_exact_pass_threshold_is_borderline():
    scores = {"screening": 3.0, "first": 3.0, "executive": 3.0}
    assert aggregate_final(scores, {}, _WEIGHTS, _THRESHOLDS)["outcome"] == OUTCOME_BORDERLINE


def test_final_hard_gate_overrides_high_score():
    scores = {"screening": 5.0, "first": 5.0, "executive": 5.0}
    result = aggregate_final(scores, {}, _WEIGHTS, _THRESHOLDS, hard_gate_failed=True)
    assert result["outcome"] == OUTCOME_REJECTED


def test_final_confidence_is_mean_of_stage_agreement():
    scores = {"screening": 3.5, "first": 3.5, "executive": 3.5}
    confidences = {"screening": 1.0, "first": 0.8, "executive": 0.6}
    result = aggregate_final(scores, confidences, _WEIGHTS, _THRESHOLDS)
    assert result["confidence"] == 0.8


def test_final_renormalizes_when_a_stage_is_missing():
    # Only screening + first present: weights 20 + 40 renormalize to 1/3 + 2/3.
    scores = {"screening": 3.0, "first": 4.5}
    result = aggregate_final(scores, {}, _WEIGHTS, _THRESHOLDS)
    assert result["final_score"] == round((3.0 * 20 + 4.5 * 40) / 60, 4)


def test_final_partial_info_passthrough():
    scores = {"screening": 4.5, "first": 4.5, "executive": 4.5}
    result = aggregate_final(scores, {}, _WEIGHTS, _THRESHOLDS, partial_info=True)
    assert result["partial_info"] is True
