"""Tests for the candidate message generator + service (SPEC 4, 18, decision 4).

Messages are template-based drafts that never leak scores or sensitive logic,
require explicit admin send, and record an audit entry on send.
"""
import pytest

from app.domain.decision import FinalDecision
from app.domain.message import MESSAGE_ACCEPT, MESSAGE_REJECT, STATUS_DRAFT, STATUS_SENT
from app.services.application_service import application_service
from app.services.audit_service import audit_service
from app.services.blueprint_service import blueprint_service
from app.services.final_decision_service import final_decision_service
from app.services.message_generator import generate_message
from app.services.message_service import MessageError, message_service


def _payload() -> dict:
    return {
        "identity": {"title": "Backend Engineer", "description": "Build APIs"},
        "evaluation": {
            "criteria": [{"name": "fit", "description": "fit", "weight": 100}],
            "stage_weights": {"screening": 20, "first": 40, "executive": 40},
        },
        "questions": [
            {"id": "f0", "stage": "first", "owner_agent": "shared", "text": "Q", "rubric_id": "r1"},
            {"id": "x0", "stage": "executive", "owner_agent": "shared", "text": "X", "rubric_id": "r1"},
        ],
        "rubrics": [{"id": "r1", "name": "r", "min_passing_score": 3, "recommended_score": 4}],
        "thresholds": {"pass_threshold": 3.0, "strong_threshold": 4.0, "hard_gate_blocks_interview": True},
    }


def _make_app_with_decision(outcome: str, *, final_score: float = 4.5) -> str:
    job = blueprint_service.create_job("Backend Engineer")
    blueprint_service.create_blueprint_version(job.id, _payload())
    active = blueprint_service.get_active_blueprint(job.id)
    candidate = application_service._candidates.create(
        full_name="Dana Cohen", email="d@example.com", phone="0500000000"
    )
    application = application_service._applications.create(
        candidate_id=candidate.id,
        job_id=job.id,
        blueprint_version_no=active.version_no,
        status="Final Decision Pending",
        availability=None,
        salary_expectation=None,
        note=None,
        consent_at="2026-06-26T00:00:00+00:00",
    )
    final_decision_service._finals.save(
        FinalDecision(
            application_id=application.id,
            outcome=outcome,
            decided_by="auto",
            final_score=final_score,
            confidence=1.0,
            partial_info=False,
            reason_codes=[],
            summary={},
            created_at="2026-06-26T00:00:00+00:00",
        )
    )
    return application.id


# --- generator (pure) ---

def test_generator_accept_mentions_name_and_role():
    body = generate_message(MESSAGE_ACCEPT, "Dana Cohen", "Backend Engineer")
    assert "Dana Cohen" in body
    assert "Backend Engineer" in body


def test_generator_reject_is_polite_and_role_specific():
    body = generate_message(MESSAGE_REJECT, "Dana Cohen", "Backend Engineer")
    assert "Backend Engineer" in body


def test_generator_unknown_type_raises():
    with pytest.raises(ValueError):
        generate_message("maybe", "Dana", "Engineer")


# --- service ---

def test_generate_accept_draft():
    app_id = _make_app_with_decision("accepted")
    draft = message_service.generate_draft(app_id)
    assert draft.type == MESSAGE_ACCEPT
    assert draft.status == STATUS_DRAFT
    assert "Backend Engineer" in draft.body


def test_generate_reject_draft():
    app_id = _make_app_with_decision("rejected")
    draft = message_service.generate_draft(app_id)
    assert draft.type == MESSAGE_REJECT


def test_draft_does_not_leak_score():
    app_id = _make_app_with_decision("accepted", final_score=4.5)
    draft = message_service.generate_draft(app_id)
    assert "4.5" not in draft.body  # no internal score in the candidate message


def test_generate_draft_before_resolution_raises():
    app_id = _make_app_with_decision("borderline")
    with pytest.raises(MessageError):
        message_service.generate_draft(app_id)


def test_generate_draft_without_decision_raises():
    # An application with no final decision at all.
    job = blueprint_service.create_job("X")
    blueprint_service.create_blueprint_version(job.id, _payload())
    active = blueprint_service.get_active_blueprint(job.id)
    candidate = application_service._candidates.create(full_name="A", email="a@a.co", phone="1")
    application = application_service._applications.create(
        candidate_id=candidate.id, job_id=job.id, blueprint_version_no=active.version_no,
        status="Applied", availability=None, salary_expectation=None, note=None,
        consent_at="2026-06-26T00:00:00+00:00",
    )
    with pytest.raises(MessageError):
        message_service.generate_draft(application.id)


def test_send_requires_a_draft():
    app_id = _make_app_with_decision("accepted")
    with pytest.raises(MessageError):
        message_service.send(app_id)


def test_send_marks_sent_and_audits():
    app_id = _make_app_with_decision("accepted")
    message_service.generate_draft(app_id)

    sent = message_service.send(app_id, sent_by="admin-1")

    assert sent.status == STATUS_SENT
    assert sent.sent_at is not None
    assert sent.sent_by == "admin-1"
    actions = [log.action for log in audit_service.list_logs(app_id)]
    assert "message_sent" in actions


def test_send_with_edited_body_overrides():
    app_id = _make_app_with_decision("accepted")
    message_service.generate_draft(app_id)
    sent = message_service.send(app_id, body="טקסט שנערך ידנית")
    assert sent.body == "טקסט שנערך ידנית"


def test_cannot_send_twice():
    app_id = _make_app_with_decision("accepted")
    message_service.generate_draft(app_id)
    message_service.send(app_id)
    with pytest.raises(MessageError):
        message_service.send(app_id)
