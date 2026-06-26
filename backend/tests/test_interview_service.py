"""Tests for the interview state machine + server-side timer (SPEC 7.3, 16, נספח ג').

The timer is enforced server-side: each served question carries a deadline
(served_at + 3 min) and the service auto-marks an elapsed question No Answer on
the next read/transition. ``now`` is injected so time can be simulated. The
module-level singleton is not reset between tests; each test builds its own
application with unique ids.
"""
from datetime import datetime, timedelta, timezone

from app.domain.interview import (
    COMPLETED,
    IN_PROGRESS,
    PARTIALLY_COMPLETED,
    SECONDS_PER_QUESTION,
    TIMED_OUT,
)
from app.services.application_service import application_service
from app.services.blueprint_service import blueprint_service
from app.services.interview_service import interview_service

T0 = datetime(2026, 6, 26, 9, 0, 0, tzinfo=timezone.utc)


def _at(seconds: float) -> datetime:
    return T0 + timedelta(seconds=seconds)


def _payload(first_owners: list[str]) -> dict:
    questions = [
        {
            "id": f"f{i}",
            "stage": "first",
            "owner_agent": owner,
            "text": f"First question {i}",
            "rubric_id": "r1",
        }
        for i, owner in enumerate(first_owners)
    ]
    # Validation requires a shared question for the executive stage too.
    questions.append(
        {
            "id": "x1",
            "stage": "executive",
            "owner_agent": "shared",
            "text": "Executive shared question",
            "rubric_id": "r1",
        }
    )
    return {
        "identity": {"title": "Backend Engineer", "description": "Build APIs"},
        "requirements": {"must_have": ["Python"], "nice_to_have": []},
        "evaluation": {
            "criteria": [{"name": "fit", "description": "overall fit", "weight": 100}],
            "stage_weights": {"screening": 20, "first": 40, "executive": 40},
        },
        "questions": questions,
        "rubrics": [
            {
                "id": "r1",
                "name": "Project rubric",
                "min_passing_score": 3,
                "recommended_score": 4,
            }
        ],
        "thresholds": {
            "pass_threshold": 3,
            "strong_threshold": 4,
            "hard_gate_blocks_interview": True,
        },
    }


def _make_application(first_owners=("hr", "senior", "shared")) -> str:
    job = blueprint_service.create_job("Backend Engineer")
    blueprint_service.create_blueprint_version(job.id, _payload(list(first_owners)))
    active = blueprint_service.get_active_blueprint(job.id)
    candidate = application_service._candidates.create(
        full_name="Dana Cohen", email="dana@example.com", phone="0500000000"
    )
    application = application_service._applications.create(
        candidate_id=candidate.id,
        job_id=job.id,
        blueprint_version_no=active.version_no,
        status="First Interview Pending",
        availability=None,
        salary_expectation=None,
        note=None,
        consent_at="2026-06-26T00:00:00+00:00",
    )
    application_service._resumes.create(
        application_id=application.id,
        storage_path="mem://resume",
        file_type="docx",
        extracted_text="Python engineer.",
    )
    return application.id


def test_start_serves_first_question_with_full_timer():
    app_id = _make_application()
    state = interview_service.start_interview(app_id, "first", now=T0)

    assert state.status == IN_PROGRESS
    assert state.current_index == 0
    assert len(state.items) == 3
    current = interview_service.get_current(state.id, now=T0)
    assert current["question_number"] == 1
    assert current["total_questions"] == 3
    assert current["owner_agent"] == "hr"
    assert current["remaining_seconds"] == SECONDS_PER_QUESTION


def test_submit_answer_records_and_advances():
    app_id = _make_application()
    iv = interview_service.start_interview(app_id, "first", now=T0)

    state = interview_service.submit_answer(iv.id, "My answer", now=_at(30))

    assert state["status"] == IN_PROGRESS
    assert state["question_number"] == 2  # advanced to the second question
    stored = interview_service.get_interview(iv.id)
    assert stored.items[0].answered is True
    assert stored.items[0].answer_text == "My answer"
    assert stored.items[0].time_spent_sec == 30


def test_answering_all_questions_completes_not_partial():
    app_id = _make_application(("hr", "shared"))
    iv = interview_service.start_interview(app_id, "first", now=T0)

    interview_service.submit_answer(iv.id, "a1", now=_at(10))
    state = interview_service.submit_answer(iv.id, "a2", now=_at(20))

    assert state["status"] == COMPLETED
    stored = interview_service.get_interview(iv.id)
    assert stored.partial is False
    assert all(item.answered for item in stored.items)


def test_timeout_marks_no_answer_and_advances():
    app_id = _make_application()
    iv = interview_service.start_interview(app_id, "first", now=T0)

    # Client timer hit zero; server validates the deadline has passed.
    state = interview_service.timeout(iv.id, now=_at(SECONDS_PER_QUESTION + 1))

    assert state["question_number"] == 2
    stored = interview_service.get_interview(iv.id)
    assert stored.items[0].answered is False
    assert stored.items[0].answer_text == ""


def test_late_answer_is_rejected_server_side():
    # A browser that POSTs an answer after the window must not be accepted.
    app_id = _make_application()
    iv = interview_service.start_interview(app_id, "first", now=T0)

    state = interview_service.submit_answer(
        iv.id, "too late", now=_at(SECONDS_PER_QUESTION + 5)
    )

    stored = interview_service.get_interview(iv.id)
    assert stored.items[0].answered is False
    assert stored.items[0].answer_text == ""
    assert state["question_number"] == 2  # the late question was timed out


def test_timeout_before_deadline_is_noop():
    # The server is authoritative: an early client timeout cannot cut a question.
    app_id = _make_application()
    iv = interview_service.start_interview(app_id, "first", now=T0)

    state = interview_service.timeout(iv.id, now=_at(10))

    assert state["question_number"] == 1
    assert state["remaining_seconds"] == SECONDS_PER_QUESTION - 10


def test_refresh_after_long_absence_catches_up_to_timed_out():
    app_id = _make_application()
    iv = interview_service.start_interview(app_id, "first", now=T0)

    # Candidate disappears well past every question's window.
    far_future = _at(SECONDS_PER_QUESTION * 10)
    state = interview_service.get_current(iv.id, now=far_future)

    assert state["status"] == TIMED_OUT
    stored = interview_service.get_interview(iv.id)
    assert all(not item.answered for item in stored.items)
    assert stored.partial is True


def test_partial_when_some_answered_some_timed_out():
    app_id = _make_application(("hr", "senior", "shared"))
    iv = interview_service.start_interview(app_id, "first", now=T0)

    interview_service.submit_answer(iv.id, "answered q0", now=_at(15))
    # Skip q1 by letting it elapse, then answer q2.
    q1_served = 15
    interview_service.timeout(iv.id, now=_at(q1_served + SECONDS_PER_QUESTION + 1))
    state = interview_service.submit_answer(
        iv.id, "answered q2", now=_at(q1_served + SECONDS_PER_QUESTION + 30)
    )

    assert state["status"] == PARTIALLY_COMPLETED
    stored = interview_service.get_interview(iv.id)
    assert stored.partial is True
    assert stored.items[0].answered is True
    assert stored.items[1].answered is False
    assert stored.items[2].answered is True


def test_remaining_seconds_decreases_with_time():
    app_id = _make_application()
    iv = interview_service.start_interview(app_id, "first", now=T0)

    current = interview_service.get_current(iv.id, now=_at(60))

    assert current["remaining_seconds"] == SECONDS_PER_QUESTION - 60


def test_blank_answer_is_recorded_as_no_answer():
    app_id = _make_application(("hr", "shared"))
    iv = interview_service.start_interview(app_id, "first", now=T0)

    state = interview_service.submit_answer(iv.id, "   ", now=_at(20))

    assert state["question_number"] == 2  # still advances
    stored = interview_service.get_interview(iv.id)
    assert stored.items[0].answered is False
    assert stored.items[0].answer_text == ""


def test_unknown_interview_returns_none():
    assert interview_service.get_current("does-not-exist", now=T0) is None
