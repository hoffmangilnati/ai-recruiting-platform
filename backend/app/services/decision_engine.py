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


# Decision outcomes (SPEC 7.6 step 7 / decision 2).
OUTCOME_ACCEPTED = "accepted"
OUTCOME_REJECTED = "rejected"
OUTCOME_BORDERLINE = "borderline"

# How a decision was reached.
DECIDED_AUTO = "auto"
DECIDED_HUMAN = "human"
DECIDED_PENDING = "pending"  # borderline awaiting HITL #3

STAGE_ORDER = ("screening", "first", "executive")


def aggregate_final(
    stage_scores: dict,
    stage_confidences: dict,
    stage_weights: dict,
    thresholds: dict,
    *,
    hard_gate_failed: bool = False,
    partial_info: bool = False,
) -> dict:
    """Combine the three stage scores into the final decision (SPEC 7.6 step 4-7).

    ``final_score`` is the weighted mean of the present stage scores using the
    blueprint ``stage_weights`` (renormalized over whichever stages have data).
    Confidence is the mean inter-agent agreement across present stages, and the
    band maps to accepted / rejected / borderline (which routes to HITL #3).
    Pure function — never mutates its inputs.
    """
    pass_threshold = thresholds.get("pass_threshold")
    strong_threshold = thresholds.get("strong_threshold")

    present = [s for s in STAGE_ORDER if s in stage_scores]
    weights = {s: float(stage_weights.get(s, 0.0)) for s in present}
    total_weight = sum(weights.values())
    if not present:
        final_score = 0.0
    elif total_weight <= 0:
        # No usable weights: fall back to an equal-weight mean.
        final_score = sum(stage_scores[s] for s in present) / len(present)
    else:
        final_score = (
            sum(stage_scores[s] * weights[s] for s in present) / total_weight
        )

    confidence = (
        sum(stage_confidences.get(s, 0.0) for s in present) / len(present)
        if present
        else 0.0
    )

    if hard_gate_failed:
        outcome, decided_by = OUTCOME_REJECTED, DECIDED_AUTO
    elif strong_threshold is not None and final_score >= strong_threshold:
        outcome, decided_by = OUTCOME_ACCEPTED, DECIDED_AUTO
    elif pass_threshold is not None and final_score < pass_threshold:
        outcome, decided_by = OUTCOME_REJECTED, DECIDED_AUTO
    else:
        outcome, decided_by = OUTCOME_BORDERLINE, DECIDED_PENDING

    return {
        "final_score": round(final_score, 4),
        "outcome": outcome,
        "decided_by": decided_by,
        "confidence": round(confidence, 4),
        "partial_info": partial_info,
    }
