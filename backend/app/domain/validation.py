"""Blueprint payload validation (SPEC section 8).

``validate_blueprint`` returns a list of human-readable error messages;
an empty list means the payload is valid. It is a pure function and
never mutates its input.
"""
from typing import TypeIs

from .blueprint import INTERVIEW_STAGES

WEIGHT_TOLERANCE = 0.01
WEIGHT_MIN = 0.0
WEIGHT_MAX = 100.0
WEIGHT_TOTAL = 100.0
SCORE_MIN = 1.0
SCORE_MAX = 5.0
MAX_QUESTIONS_PER_STAGE = 5


def _is_number(value: object) -> TypeIs[float | int]:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_blueprint(payload: dict) -> list[str]:
    errors: list[str] = []

    evaluation = payload.get("evaluation", {})
    if not isinstance(evaluation, dict):
        errors.append("evaluation must be an object")
        evaluation = {}

    criteria = evaluation.get("criteria", [])
    if not isinstance(criteria, list):
        errors.append("evaluation.criteria must be a list")
        criteria = []

    stage_weights = evaluation.get("stage_weights", {})
    if not isinstance(stage_weights, dict):
        errors.append("evaluation.stage_weights must be an object")
        stage_weights = {}

    questions = payload.get("questions", [])
    if not isinstance(questions, list):
        errors.append("questions must be a list")
        questions = []

    rubrics = payload.get("rubrics", [])
    if not isinstance(rubrics, list):
        errors.append("rubrics must be a list")
        rubrics = []

    thresholds = payload.get("thresholds", {})
    if not isinstance(thresholds, dict):
        errors.append("thresholds must be an object")
        thresholds = {}

    errors += _validate_criteria(criteria)
    errors += _validate_stage_weights(stage_weights)
    errors += _validate_questions(questions, rubrics)
    errors += _validate_thresholds(thresholds)
    errors += _validate_rubrics(rubrics)

    return errors


def _validate_criteria(criteria: list[dict]) -> list[str]:
    errors: list[str] = []
    if not criteria:
        errors.append("evaluation.criteria must not be empty")
        return errors
    for c in criteria:
        if not isinstance(c, dict):
            errors.append("each criterion must be an object")
            continue
        weight = c.get("weight")
        if not _is_number(weight) or not (WEIGHT_MIN <= weight <= WEIGHT_MAX):
            errors.append(f"criterion '{c.get('name')}' weight must be within [0, 100]")
    total = sum(
        c.get("weight", 0)
        for c in criteria
        if isinstance(c, dict) and _is_number(c.get("weight"))
    )
    if abs(total - WEIGHT_TOTAL) > WEIGHT_TOLERANCE:
        errors.append(f"sum of criteria weights must equal 100 (got {total})")
    return errors


def _validate_stage_weights(stage_weights: dict) -> list[str]:
    total = sum(v for v in stage_weights.values() if _is_number(v))
    if abs(total - WEIGHT_TOTAL) > WEIGHT_TOLERANCE:
        return [f"stage_weights values must sum to 100 (got {total})"]
    return []


def _validate_questions(questions: list[dict], rubrics: list[dict]) -> list[str]:
    errors: list[str] = []
    rubric_ids = {r.get("id") for r in rubrics if isinstance(r, dict)}

    if not questions:
        errors.append("questions must not be empty")

    for q in questions:
        if not isinstance(q, dict):
            errors.append("each question must be an object")
            continue
        if q.get("rubric_id") not in rubric_ids:
            errors.append(
                f"question '{q.get('id')}' references unknown rubric_id "
                f"'{q.get('rubric_id')}'"
            )
        if q.get("stage") not in INTERVIEW_STAGES:
            errors.append(
                f"question '{q.get('id')}' has invalid stage '{q.get('stage')}' "
                f"(allowed: first, executive)"
            )

    for stage in INTERVIEW_STAGES:
        stage_questions = [
            q for q in questions if isinstance(q, dict) and q.get("stage") == stage
        ]
        if not any(q.get("owner_agent") == "shared" for q in stage_questions):
            errors.append(f"stage '{stage}' must have at least one 'shared' question")
        if len(stage_questions) > MAX_QUESTIONS_PER_STAGE:
            errors.append(
                f"stage '{stage}' must have at most 5 questions "
                f"(got {len(stage_questions)})"
            )

    return errors


def _validate_thresholds(thresholds: dict) -> list[str]:
    errors: list[str] = []
    pass_t = thresholds.get("pass_threshold")
    strong_t = thresholds.get("strong_threshold")

    for label, value in (("pass_threshold", pass_t), ("strong_threshold", strong_t)):
        if not _is_number(value) or not (SCORE_MIN <= value <= SCORE_MAX):
            errors.append(f"{label} must be within [1, 5]")

    if _is_number(pass_t) and _is_number(strong_t) and not pass_t < strong_t:
        errors.append("pass_threshold must be less than strong_threshold")

    return errors


def _validate_rubrics(rubrics: list[dict]) -> list[str]:
    errors: list[str] = []
    for r in rubrics:
        if not isinstance(r, dict):
            errors.append("each rubric must be an object")
            continue
        for label in ("min_passing_score", "recommended_score"):
            value = r.get(label)
            if not _is_number(value) or not (SCORE_MIN <= value <= SCORE_MAX):
                errors.append(f"rubric '{r.get('id')}' {label} must be within [1, 5]")
    return errors
