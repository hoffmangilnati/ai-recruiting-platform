"""Deterministic screening Decision Engine (SPEC 7.6, not an agent).

Pure functions that aggregate the two equal-weight screening agents into a
decision. The two agents run independently, so confidence is their level of
agreement (``1 - normalized score gap``), a missing critical must-have trips
a configurable hard gate, and the band maps to a continue/reject
recommendation. Inputs are never mutated.
"""
from app.domain.screening import (
    RECOMMEND_CONTINUE,
    RECOMMEND_REJECT,
    SCORE_MAX,
    SCORE_MIN,
    AgentScreening,
)

_SCORE_RANGE = SCORE_MAX - SCORE_MIN


def aggregate_screening(
    hr: AgentScreening, senior: AgentScreening, blueprint_payload: dict
) -> dict:
    """Combine the HR and Senior screenings into a screening decision.

    Returns ``total_score``, ``recommendation``, ``confidence`` and
    ``hard_gate_failed`` (SPEC 7.6 steps 3, 5, 6, 7).
    """
    thresholds = blueprint_payload.get("thresholds", {})
    pass_threshold = thresholds.get("pass_threshold")
    hard_gate_blocks = thresholds.get("hard_gate_blocks_interview", True)

    # Equal weight (SPEC 7.6 step 3): plain mean of the two agent scores.
    total_score = (hr.score + senior.score) / 2

    # Hard gate (SPEC 7.6 step 5): union of both agents' missing must-haves.
    missing_must = set(hr.missing_must) | set(senior.missing_must)
    hard_gate_failed = bool(missing_must) and bool(hard_gate_blocks)

    # Confidence = inter-agent agreement (SPEC decisions 10, 7.6 step 6).
    confidence = 1 - abs(hr.score - senior.score) / _SCORE_RANGE

    if hard_gate_failed:
        recommendation = RECOMMEND_REJECT
    elif total_score >= pass_threshold:
        recommendation = RECOMMEND_CONTINUE
    else:
        recommendation = RECOMMEND_REJECT

    return {
        "total_score": total_score,
        "recommendation": recommendation,
        "confidence": confidence,
        "hard_gate_failed": hard_gate_failed,
    }
