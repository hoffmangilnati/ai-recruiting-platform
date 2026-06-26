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
from app.services.decision_engine import aggregate_screening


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
