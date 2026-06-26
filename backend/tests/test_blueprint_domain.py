"""Unit tests for the Blueprint domain dataclasses (SPEC sections 8, 9)."""
import dataclasses

import pytest

from app.domain.blueprint import (
    INTERVIEW_STAGES,
    OWNER_AGENTS,
    Blueprint,
    Criterion,
    Evaluation,
    Identity,
    Question,
    ReasonCode,
    Requirements,
    Rubric,
    RubricLevel,
    StageWeights,
    Thresholds,
)


def build_blueprint() -> Blueprint:
    levels = {
        n: RubricLevel(description=f"L{n}", weak_example="w", strong_example="s")
        for n in range(1, 6)
    }
    rubric = Rubric(
        id="r1",
        name="Rubric 1",
        description="Evaluates the answer.",
        weight=100.0,
        question_type="open",
        evaluation_type="professional",
        positive_indicators=["concrete examples"],
        negative_indicators=["vague"],
        levels=levels,
        min_passing_score=3.0,
        recommended_score=4.0,
    )
    return Blueprint(
        identity=Identity(
            title="Backend Engineer",
            professional_domain="Software",
            seniority_level="Senior",
            difficulty_level="Hard",
            role_purpose="Build the backend.",
            description="Owns the API.",
            responsibilities=["Design APIs"],
        ),
        requirements=Requirements(
            must_have=["Python"],
            nice_to_have=["Flask"],
            years_experience=5,
            technologies=["Python"],
            tools=["Git"],
            hard_skills=["API design"],
            soft_skills=["Communication"],
        ),
        evaluation=Evaluation(
            criteria=[Criterion(name="Depth", description="Depth", weight=100.0)],
            stage_weights=StageWeights(screening=20.0, first=40.0, executive=40.0),
        ),
        questions=[
            Question(id="q1", stage="first", owner_agent="shared", text="?", rubric_id="r1"),
        ],
        rubrics=[rubric],
        thresholds=Thresholds(
            pass_threshold=3.0, strong_threshold=4.0, hard_gate_blocks_interview=True
        ),
        reason_codes=[ReasonCode(code="MUST", description="Missing must", category="screening")],
    )


def test_build_blueprint_has_expected_structure():
    bp = build_blueprint()
    assert isinstance(bp, Blueprint)
    assert bp.identity.title == "Backend Engineer"
    assert bp.requirements.years_experience == 5
    assert bp.evaluation.stage_weights.first == 40.0
    assert bp.questions[0].rubric_id == "r1"
    assert bp.rubrics[0].id == "r1"
    assert bp.thresholds.hard_gate_blocks_interview is True
    assert bp.reason_codes[0].code == "MUST"


def test_rubric_levels_are_keyed_one_to_five():
    bp = build_blueprint()
    levels = bp.rubrics[0].levels
    assert set(levels.keys()) == {1, 2, 3, 4, 5}
    assert isinstance(levels[1], RubricLevel)
    assert levels[5].description == "L5"


def test_question_fields():
    q = Question(id="qx", stage="executive", owner_agent="manager", text="Lead?", rubric_id="r1")
    assert q.stage in INTERVIEW_STAGES
    assert q.owner_agent in OWNER_AGENTS


def test_constants_match_spec():
    assert INTERVIEW_STAGES == ("first", "executive")
    assert OWNER_AGENTS == ("hr", "senior", "manager", "executive", "shared")


def test_blueprint_dataclasses_are_immutable():
    bp = build_blueprint()
    with pytest.raises(dataclasses.FrozenInstanceError):
        bp.identity.title = "changed"
