"""Interview service: continuous-chat state machine + server-side timer.

Drives one stage's fixed blueprint questions (SPEC 7.3): one question at a time,
3 fixed minutes each, auto-advance, no going back. The timer is authoritative on
the server (SPEC 16): each served question stores ``served_at`` and a question
whose 3-minute window has elapsed is marked **No Answer** automatically on the
next read or transition — so a refresh after an absence restores the true state
and a late browser answer can never be accepted. ``now`` is injected (defaults to
real UTC) so the timer is deterministically testable.

Reads questions from the active Job Blueprint via ``blueprint_service`` and the
application via ``application_service`` — the same source of truth as the rest of
the pipeline. Every transition rebuilds a new frozen ``Interview`` (no mutation).
"""
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from app.domain.interview import (
    COMPLETED,
    IN_PROGRESS,
    INTERVIEW_STAGES,
    MAX_QUESTIONS,
    PARTIALLY_COMPLETED,
    SECONDS_PER_QUESTION,
    TIMED_OUT,
    Interview,
    InterviewItem,
)
from app.repositories.factory import make_interview_repo
from app.repositories.interview_repository import (
    InMemoryInterviewRepository,
    new_id,
)
from app.services.application_service import application_service
from app.services.blueprint_service import blueprint_service


# Upper bound on a single answer (defensive): a real answer in 3 minutes is far
# smaller, and the value is deep-copied on every later transition.
MAX_ANSWER_CHARS = 10_000


class InterviewError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def _now_dt(now: datetime | None) -> datetime:
    return now or datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def _parse(iso: str) -> datetime:
    return datetime.fromisoformat(iso)


def _deadline(item: InterviewItem) -> datetime | None:
    if item.served_at is None:
        return None
    return _parse(item.served_at) + timedelta(seconds=SECONDS_PER_QUESTION)


class InterviewService:
    def __init__(self, interviews: InMemoryInterviewRepository) -> None:
        self._interviews = interviews

    # --- lifecycle -------------------------------------------------------

    def start_interview(
        self, application_id: str, stage: str, now: datetime | None = None
    ) -> Interview:
        if stage not in INTERVIEW_STAGES:
            raise InterviewError(f"invalid interview stage '{stage}'")
        if application_service._applications.get(application_id) is None:
            raise InterviewError("application not found")

        # Idempotent: re-starting the same stage returns the existing interview.
        existing = self._interviews.get_by_application_and_stage(application_id, stage)
        if existing is not None:
            return existing

        items = self._build_items(application_id, stage)
        if not items:
            raise InterviewError(f"no '{stage}' questions in blueprint")

        now_dt = _now_dt(now)
        served_first = (replace(items[0], served_at=_iso(now_dt)),) + tuple(items[1:])
        interview = Interview(
            id=new_id(),
            application_id=application_id,
            stage=stage,
            status=IN_PROGRESS,
            current_index=0,
            items=served_first,
            started_at=_iso(now_dt),
            ended_at=None,
            partial=False,
        )
        return self._interviews.save(interview)

    def get_interview(self, interview_id: str) -> Interview | None:
        return self._interviews.get(interview_id)

    def get_by_application_and_stage(
        self, application_id: str, stage: str
    ) -> Interview | None:
        return self._interviews.get_by_application_and_stage(application_id, stage)

    def set_status(self, interview_id: str, status: str) -> Interview | None:
        # Used by the evaluation step to move through Evaluation In Progress ->
        # Evaluated (SPEC appendix ב'); the candidate transitions never call this.
        interview = self._interviews.get(interview_id)
        if interview is None:
            return None
        return self._interviews.save(replace(interview, status=status))

    # --- candidate transitions (all timer-checked) -----------------------

    def get_current(self, interview_id: str, now: datetime | None = None) -> dict | None:
        interview = self._interviews.get(interview_id)
        if interview is None:
            return None
        now_dt = _now_dt(now)
        interview = self._catch_up(interview, now_dt)
        saved = self._interviews.save(interview)
        return self._state(saved, now_dt)

    def submit_answer(
        self, interview_id: str, answer_text: str, now: datetime | None = None
    ) -> dict | None:
        interview = self._interviews.get(interview_id)
        if interview is None:
            return None
        now_dt = _now_dt(now)
        if interview.status != IN_PROGRESS:
            return self._state(interview, now_dt)

        item = interview.items[interview.current_index]
        deadline = _deadline(item)
        if deadline is not None and now_dt >= deadline:
            # The window elapsed: reject the late answer and time the question out
            # (server-authoritative — the browser cannot bypass this).
            interview = self._catch_up(interview, now_dt)
        else:
            interview = self._record_and_advance(interview, answer_text, now_dt)
        saved = self._interviews.save(interview)
        return self._state(saved, now_dt)

    def timeout(self, interview_id: str, now: datetime | None = None) -> dict | None:
        interview = self._interviews.get(interview_id)
        if interview is None:
            return None
        now_dt = _now_dt(now)
        if interview.status != IN_PROGRESS:
            return self._state(interview, now_dt)
        # Only advances if the deadline has actually passed; an early client
        # timeout is a no-op (the question cannot be cut short).
        interview = self._catch_up(interview, now_dt)
        saved = self._interviews.save(interview)
        return self._state(saved, now_dt)

    # --- internal state machine -----------------------------------------

    def _build_items(self, application_id: str, stage: str) -> list[InterviewItem]:
        application = application_service._applications.get(application_id)
        if application is None:
            return []
        version = blueprint_service.get_active_blueprint(application.job_id)
        payload = version.payload if version is not None else {}
        questions = [
            q
            for q in payload.get("questions", [])
            if isinstance(q, dict) and q.get("stage") == stage
        ][:MAX_QUESTIONS]
        return [
            InterviewItem(
                order=i,
                blueprint_question_id=str(q.get("id", "")),
                owner_agent=str(q.get("owner_agent", "")),
                text=str(q.get("text", "")),
                rubric_id=str(q.get("rubric_id", "")),
                served_at=None,
                answered=False,
                answer_text="",
                time_spent_sec=None,
            )
            for i, q in enumerate(questions)
        ]

    def _catch_up(self, interview: Interview, now_dt: datetime) -> Interview:
        # Expire every question whose window has elapsed, cascading through an
        # absence (each newly-served question is anchored at the prior deadline).
        while interview.status == IN_PROGRESS:
            deadline = _deadline(interview.items[interview.current_index])
            if deadline is not None and now_dt >= deadline:
                interview = self._expire_current(interview, deadline)
            else:
                break
        return interview

    def _expire_current(self, interview: Interview, deadline: datetime) -> Interview:
        idx = interview.current_index
        items = list(interview.items)
        items[idx] = replace(
            items[idx], answered=False, answer_text="", time_spent_sec=SECONDS_PER_QUESTION
        )
        return self._advance(replace(interview, items=tuple(items)), deadline)

    def _record_and_advance(
        self, interview: Interview, answer_text: str, now_dt: datetime
    ) -> Interview:
        idx = interview.current_index
        item = interview.items[idx]
        elapsed = int((now_dt - _parse(item.served_at)).total_seconds())
        time_spent = max(0, min(SECONDS_PER_QUESTION, elapsed))
        # A blank submission is a deliberate skip -> No Answer (keeps the
        # answered/No-Answer semantics the timer design relies on).
        text = answer_text.strip()
        answered = bool(text)
        items = list(interview.items)
        items[idx] = replace(
            item,
            answered=answered,
            answer_text=answer_text[:MAX_ANSWER_CHARS] if answered else "",
            time_spent_sec=time_spent,
        )
        return self._advance(replace(interview, items=tuple(items)), now_dt)

    def _advance(self, interview: Interview, anchor: datetime) -> Interview:
        next_idx = interview.current_index + 1
        if next_idx >= len(interview.items):
            return self._finalize(interview, anchor)
        items = list(interview.items)
        items[next_idx] = replace(items[next_idx], served_at=_iso(anchor))
        return replace(interview, items=tuple(items), current_index=next_idx)

    @staticmethod
    def _finalize(interview: Interview, ended: datetime) -> Interview:
        answered = [item.answered for item in interview.items]
        if all(answered):
            status, partial = COMPLETED, False
        elif not any(answered):
            status, partial = TIMED_OUT, True
        else:
            status, partial = PARTIALLY_COMPLETED, True
        return replace(
            interview,
            status=status,
            partial=partial,
            ended_at=_iso(ended),
            current_index=len(interview.items),
        )

    @staticmethod
    def _state(interview: Interview, now_dt: datetime) -> dict:
        state = {
            "interview_id": interview.id,
            "application_id": interview.application_id,
            "stage": interview.stage,
            "status": interview.status,
            "total_questions": len(interview.items),
            "answered_count": sum(1 for it in interview.items if it.answered),
            "partial": interview.partial,
        }
        if interview.status == IN_PROGRESS:
            item = interview.items[interview.current_index]
            elapsed = int((now_dt - _parse(item.served_at)).total_seconds())
            remaining = max(0, min(SECONDS_PER_QUESTION, SECONDS_PER_QUESTION - elapsed))
            state.update(
                {
                    "question_number": interview.current_index + 1,
                    "blueprint_question_id": item.blueprint_question_id,
                    "owner_agent": item.owner_agent,
                    "text": item.text,
                    "remaining_seconds": remaining,
                }
            )
        return state


def transcript(interview: Interview) -> list[dict]:
    """The full Q&A log (SPEC 11 interview_transcripts), in question order."""
    return [
        {
            "order": item.order,
            "owner_agent": item.owner_agent,
            "blueprint_question_id": item.blueprint_question_id,
            "question": item.text,
            "answer": item.answer_text if item.answered else None,
            "answered": item.answered,
        }
        for item in interview.items
    ]


def served_transcript(interview: Interview) -> list[dict]:
    """The Q&A log for questions reached so far (SPEC 5, 17): drives the
    candidate chat transcript. Never reveals a not-yet-served question's text,
    preserving the one-question-at-a-time sequencing."""
    return [
        item for item in transcript(interview) if item["order"] <= interview.current_index
    ]


# Shared module-level singleton (Postgres when DATABASE_URL is set, else in-memory).
interview_service = InterviewService(make_interview_repo())
