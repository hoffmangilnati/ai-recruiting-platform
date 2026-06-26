"""Unit tests for blueprint payload validation (SPEC section 8).

One test per validation rule: a broken payload yields the relevant
error, a valid payload yields no errors.
"""
from app.domain.validation import validate_blueprint


def build_valid_payload() -> dict:
    """Minimal VALID Blueprint payload used as the baseline for tests."""
    return {
        "identity": {
            "title": "Backend Engineer",
            "professional_domain": "Software",
            "seniority_level": "Senior",
            "difficulty_level": "Hard",
            "role_purpose": "Build the backend.",
            "description": "Owns the API and services.",
            "responsibilities": ["Design APIs", "Write tests"],
        },
        "requirements": {
            "must_have": ["Python"],
            "nice_to_have": ["Flask"],
            "years_experience": 5,
            "technologies": ["Python", "PostgreSQL"],
            "tools": ["Git"],
            "hard_skills": ["API design"],
            "soft_skills": ["Communication"],
        },
        "evaluation": {
            "criteria": [
                {"name": "Technical depth", "description": "Depth of knowledge", "weight": 50.0},
                {"name": "Communication", "description": "Clarity", "weight": 50.0},
            ],
            "stage_weights": {"screening": 20.0, "first": 40.0, "executive": 40.0},
        },
        "questions": [
            {"id": "q1", "stage": "first", "owner_agent": "hr", "text": "Why here?", "rubric_id": "r1"},
            {"id": "q2", "stage": "first", "owner_agent": "shared", "text": "Tell me more.", "rubric_id": "r2"},
            {"id": "q3", "stage": "executive", "owner_agent": "manager", "text": "Lead?", "rubric_id": "r1"},
            {"id": "q4", "stage": "executive", "owner_agent": "shared", "text": "Strategy?", "rubric_id": "r2"},
        ],
        "rubrics": [
            _rubric("r1"),
            _rubric("r2"),
        ],
        "thresholds": {
            "pass_threshold": 3.0,
            "strong_threshold": 4.0,
            "hard_gate_blocks_interview": True,
        },
        "reason_codes": [
            {"code": "MISSING_MUST", "description": "Missing a must-have", "category": "screening"},
        ],
    }


def _rubric(rid: str) -> dict:
    return {
        "id": rid,
        "name": f"Rubric {rid}",
        "description": "Evaluates the answer.",
        "weight": 100.0,
        "question_type": "open",
        "evaluation_type": "professional",
        "positive_indicators": ["concrete examples"],
        "negative_indicators": ["vague"],
        "levels": {
            1: {"description": "Very Weak", "weak_example": "w", "strong_example": "s"},
            2: {"description": "Weak", "weak_example": "w", "strong_example": "s"},
            3: {"description": "Acceptable", "weak_example": "w", "strong_example": "s"},
            4: {"description": "Strong", "weak_example": "w", "strong_example": "s"},
            5: {"description": "Excellent", "weak_example": "w", "strong_example": "s"},
        },
        "min_passing_score": 3.0,
        "recommended_score": 4.0,
    }


def test_valid_payload_has_no_errors():
    assert validate_blueprint(build_valid_payload()) == []


def test_validate_does_not_mutate_payload():
    payload = build_valid_payload()
    payload["evaluation"]["criteria"][0]["weight"] = 999.0  # make it invalid
    snapshot = build_valid_payload()
    snapshot["evaluation"]["criteria"][0]["weight"] = 999.0
    validate_blueprint(payload)
    assert payload == snapshot  # unchanged by validation


def test_criteria_must_not_be_empty():
    payload = build_valid_payload()
    payload["evaluation"]["criteria"] = []
    errors = validate_blueprint(payload)
    assert any("criteria" in e and "empty" in e for e in errors)


def test_criterion_weight_out_of_range():
    payload = build_valid_payload()
    payload["evaluation"]["criteria"][0]["weight"] = 150.0
    errors = validate_blueprint(payload)
    assert any("weight" in e and "100" in e for e in errors)


def test_criteria_weights_must_sum_to_100():
    payload = build_valid_payload()
    payload["evaluation"]["criteria"][1]["weight"] = 30.0  # 50 + 30 = 80
    errors = validate_blueprint(payload)
    assert any("sum of criteria weights" in e for e in errors)


def test_stage_weights_must_sum_to_100():
    payload = build_valid_payload()
    payload["evaluation"]["stage_weights"]["executive"] = 10.0  # 20 + 40 + 10 = 70
    errors = validate_blueprint(payload)
    assert any("stage_weights" in e for e in errors)


def test_question_references_unknown_rubric():
    payload = build_valid_payload()
    payload["questions"][0]["rubric_id"] = "does-not-exist"
    errors = validate_blueprint(payload)
    assert any("rubric_id" in e and "does-not-exist" in e for e in errors)


def test_threshold_out_of_range():
    payload = build_valid_payload()
    payload["thresholds"]["strong_threshold"] = 9.0  # outside [1, 5]
    errors = validate_blueprint(payload)
    assert any("strong_threshold" in e and "1, 5" in e for e in errors)


def test_pass_threshold_must_be_below_strong():
    payload = build_valid_payload()
    payload["thresholds"]["pass_threshold"] = 4.5  # >= strong (4.0)
    errors = validate_blueprint(payload)
    assert any("pass_threshold" in e and "strong_threshold" in e for e in errors)


def test_interview_stage_must_have_shared_question():
    payload = build_valid_payload()
    # remove the shared question from the 'first' stage
    payload["questions"] = [q for q in payload["questions"]
                            if not (q["stage"] == "first" and q["owner_agent"] == "shared")]
    errors = validate_blueprint(payload)
    assert any("first" in e and "shared" in e for e in errors)


def test_interview_stage_must_have_at_most_5_questions():
    payload = build_valid_payload()
    extra = [
        {"id": f"x{i}", "stage": "first", "owner_agent": "senior", "text": "?", "rubric_id": "r1"}
        for i in range(4)
    ]
    payload["questions"] = payload["questions"] + extra  # 'first' now has 6 questions
    errors = validate_blueprint(payload)
    assert any("first" in e and "5" in e for e in errors)


def test_questions_only_allowed_for_interview_stages():
    payload = build_valid_payload()
    payload["questions"][0]["stage"] = "screening"  # not an interview stage
    errors = validate_blueprint(payload)
    assert any("q1" in e and "stage" in e for e in errors)


def test_rubric_min_passing_score_out_of_range():
    payload = build_valid_payload()
    payload["rubrics"][0]["min_passing_score"] = 0.0  # below 1
    errors = validate_blueprint(payload)
    assert any("min_passing_score" in e for e in errors)


def test_rubric_recommended_score_out_of_range():
    payload = build_valid_payload()
    payload["rubrics"][0]["recommended_score"] = 6.0  # above 5
    errors = validate_blueprint(payload)
    assert any("recommended_score" in e for e in errors)


def test_questions_must_not_be_empty():
    payload = build_valid_payload()
    payload["questions"] = []
    errors = validate_blueprint(payload)
    assert any("questions" in e and "empty" in e for e in errors)


def test_interview_stage_with_no_questions_still_requires_shared():
    # Dropping every 'executive' question must still flag the missing shared
    # question for that interview (the empty-stage path must not be skipped).
    payload = build_valid_payload()
    payload["questions"] = [q for q in payload["questions"] if q["stage"] != "executive"]
    errors = validate_blueprint(payload)
    assert any("executive" in e and "shared" in e for e in errors)


def test_malformed_container_types_yield_errors_not_exceptions():
    # Each wrong-typed container must produce validation errors, never raise.
    malformed = (
        {"evaluation": "x"},
        {"evaluation": {"criteria": "x"}},
        {"evaluation": {"stage_weights": []}},
        {"thresholds": []},
        {"questions": [1]},
        {"questions": 1},
        {"rubrics": "x"},
    )
    for payload in malformed:
        assert validate_blueprint(payload)  # non-empty list, no exception
