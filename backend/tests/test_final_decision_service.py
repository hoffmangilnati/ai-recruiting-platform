"""Tests for the final decision service (SPEC 7.6, decision 2, appendix א').

Stage results are seeded directly into the in-memory repos so each decision band
is controllable: strong -> auto Accepted, fail -> auto Rejected, borderline ->
Final Human Review Pending, then resolved by an admin's human decision.
"""
import pytest

from app.domain.evaluation import AgentEvaluation
from app.domain.screening import AgentScreening, ScreeningReport
from app.services.application_service import application_service
from app.services.blueprint_service import blueprint_service
from app.services.decision_engine import (
    DECIDED_AUTO,
    DECIDED_HUMAN,
    OUTCOME_ACCEPTED,
    OUTCOME_BORDERLINE,
    OUTCOME_REJECTED,
)
from app.services.final_decision_service import (
    FinalDecisionError,
    final_decision_service,
)
from app.services.interview_evaluation_service import interview_evaluation_service
from app.services.interview_service import interview_service
from app.services.screening_service import screening_service


def _payload() -> dict:
    return {
        "identity": {"title": "Backend Engineer", "description": "Build APIs"},
        "requirements": {"must_have": ["Python"], "nice_to_have": []},
        "evaluation": {
            "criteria": [{"name": "fit", "description": "overall fit", "weight": 100}],
            "stage_weights": {"screening": 20, "first": 40, "executive": 40},
        },
        "questions": [
            {"id": "f0", "stage": "first", "owner_agent": "shared", "text": "Q", "rubric_id": "r1"},
            {"id": "x0", "stage": "executive", "owner_agent": "shared", "text": "X", "rubric_id": "r1"},
        ],
        "rubrics": [
            {"id": "r1", "name": "rubric", "min_passing_score": 3, "recommended_score": 4}
        ],
        "thresholds": {
            "pass_threshold": 3.0,
            "strong_threshold": 4.0,
            "hard_gate_blocks_interview": True,
        },
    }


def _make_application() -> str:
    job = blueprint_service.create_job("Backend Engineer")
    blueprint_service.create_blueprint_version(job.id, _payload())
    active = blueprint_service.get_active_blueprint(job.id)
    candidate = application_service._candidates.create(
        full_name="Dana", email="d@example.com", phone="0500000000"
    )
    application = application_service._applications.create(
        candidate_id=candidate.id,
        job_id=job.id,
        blueprint_version_no=active.version_no,
        status="Executive Interview In Progress",
        availability=None,
        salary_expectation=None,
        note=None,
        consent_at="2026-06-26T00:00:00+00:00",
    )
    return application.id


def _agent_screening(score: float, missing=()) -> AgentScreening:
    return AgentScreening(
        agent="hr",
        score=score,
        strengths=[],
        weaknesses=[],
        gaps=[],
        missing_must=list(missing),
        risks=[],
        reason_codes=[],
        recommendation="continue",
        explanation="",
        confidence=1.0,
        quotes=[],
    )


def _agent_eval(name: str, crew: str, stage: str, score: float, partial=False) -> AgentEvaluation:
    return AgentEvaluation(
        agent_name=name,
        crew_name=crew,
        stage=stage,
        overall_score=score,
        reasoning="",
        confidence=1.0,
        partial=partial,
        rubric_scores=[],
        reason_codes=[],
    )


def _seed(app_id: str, screening: float, first: float, executive: float, missing=()):
    report = ScreeningReport(
        application_id=app_id,
        hr=_agent_screening(screening, missing),
        senior=_agent_screening(screening),
        total_score=screening,
        recommendation="continue",
        confidence=1.0,
        partial=False,
        created_at="2026-06-26T00:00:00+00:00",
    )
    screening_service._reports.save_report(report)

    first_iv = interview_service.start_interview(app_id, "first")
    interview_evaluation_service._evaluations.save_for_interview(
        first_iv.id,
        [
            _agent_eval("hr", "first_interview", "first", first),
            _agent_eval("senior", "first_interview", "first", first),
        ],
    )
    exec_iv = interview_service.start_interview(app_id, "executive")
    interview_evaluation_service._evaluations.save_for_interview(
        exec_iv.id,
        [
            _agent_eval("manager", "executive_interview", "executive", executive),
            _agent_eval("executive", "executive_interview", "executive", executive),
        ],
    )


def _status(app_id: str) -> str:
    return application_service.get_application(app_id).status


def test_finalize_strong_auto_accepts():
    app_id = _make_application()
    _seed(app_id, screening=4.5, first=4.5, executive=4.5)

    decision = final_decision_service.finalize(app_id)

    assert decision.outcome == OUTCOME_ACCEPTED
    assert decision.decided_by == DECIDED_AUTO
    assert decision.final_score == 4.5
    assert _status(app_id) == "Accepted"
    # The Final Decision Report carries the per-stage breakdown (SPEC 12).
    assert set(decision.summary["stage_scores"]) == {"screening", "first", "executive"}


def test_finalize_fail_auto_rejects():
    app_id = _make_application()
    _seed(app_id, screening=2.0, first=2.0, executive=2.0)

    decision = final_decision_service.finalize(app_id)

    assert decision.outcome == OUTCOME_REJECTED
    assert _status(app_id) == "Rejected"


def test_finalize_borderline_routes_to_human_review():
    app_id = _make_application()
    _seed(app_id, screening=3.5, first=3.5, executive=3.5)

    decision = final_decision_service.finalize(app_id)

    assert decision.outcome == OUTCOME_BORDERLINE
    assert _status(app_id) == "Final Human Review Pending"


def test_hard_gate_missing_must_forces_reject_despite_high_scores():
    app_id = _make_application()
    _seed(app_id, screening=5.0, first=5.0, executive=5.0, missing=["Python"])

    decision = final_decision_service.finalize(app_id)

    assert decision.outcome == OUTCOME_REJECTED
    assert _status(app_id) == "Rejected"


def test_human_decision_resolves_borderline_to_accepted():
    app_id = _make_application()
    _seed(app_id, screening=3.5, first=3.5, executive=3.5)
    final_decision_service.finalize(app_id)

    resolved = final_decision_service.record_human_decision(app_id, "accept", admin_id="admin-1")

    assert resolved.outcome == OUTCOME_ACCEPTED
    assert resolved.decided_by == DECIDED_HUMAN
    assert _status(app_id) == "Accepted"
    assert len(final_decision_service.get_human_decisions(app_id)) == 1


def test_human_decision_reject_sets_rejected():
    app_id = _make_application()
    _seed(app_id, screening=3.5, first=3.5, executive=3.5)
    final_decision_service.finalize(app_id)

    final_decision_service.record_human_decision(app_id, "reject")

    assert _status(app_id) == "Rejected"


def test_human_decision_rejected_on_non_borderline():
    app_id = _make_application()
    _seed(app_id, screening=4.5, first=4.5, executive=4.5)
    final_decision_service.finalize(app_id)  # auto-accepted, not borderline

    with pytest.raises(FinalDecisionError):
        final_decision_service.record_human_decision(app_id, "accept")


def test_human_decision_invalid_value_raises():
    app_id = _make_application()
    _seed(app_id, screening=3.5, first=3.5, executive=3.5)
    final_decision_service.finalize(app_id)

    with pytest.raises(FinalDecisionError):
        final_decision_service.record_human_decision(app_id, "maybe")
