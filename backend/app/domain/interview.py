"""Interview domain dataclasses (SPEC 7.3, 10, 11, 16, appendix ב').

An interview runs the blueprint's fixed questions for one stage as a single
continuous chat: one question at a time, 3 fixed minutes each, no going back
(SPEC decisions 5, 6). The timer is enforced server-side — each item records
``served_at`` and a question whose window elapsed is marked No Answer
automatically (SPEC 16). These frozen dataclasses describe the ``interviews`` /
``interview_questions`` / ``interview_answers`` rows persisted later in Postgres;
they are stored immutably (every transition produces a new ``Interview``).
"""
from dataclasses import dataclass

# Interview stages that carry questions (SPEC 6): screening has none.
STAGE_FIRST = "first"
STAGE_EXECUTIVE = "executive"
INTERVIEW_STAGES = (STAGE_FIRST, STAGE_EXECUTIVE)

# Interview Status (SPEC appendix ב').
NOT_STARTED = "Not Started"
IN_PROGRESS = "In Progress"
COMPLETED = "Completed"
TIMED_OUT = "Timed Out"
PARTIALLY_COMPLETED = "Partially Completed"
EVALUATION_IN_PROGRESS = "Evaluation In Progress"
EVALUATED = "Evaluated"
FAILED = "Failed"

# Terminal "the candidate finished answering" states (before evaluation).
DELIVERED_STATUSES = (COMPLETED, TIMED_OUT, PARTIALLY_COMPLETED)

# Fixed pacing (SPEC decision 6): 3 minutes per question, at most 5 questions.
SECONDS_PER_QUESTION = 180
MAX_QUESTIONS = 5


@dataclass(frozen=True)
class InterviewItem:
    """One served question and its answer state (timer anchored at served_at)."""

    order: int
    blueprint_question_id: str
    owner_agent: str  # one of OWNER_AGENTS (SPEC 8)
    text: str
    rubric_id: str
    served_at: str | None  # ISO 8601; set when the question is first shown
    answered: bool
    answer_text: str
    time_spent_sec: int | None


@dataclass(frozen=True)
class Interview:
    id: str
    application_id: str
    stage: str  # one of INTERVIEW_STAGES
    status: str  # one of the Interview Status values above
    current_index: int  # 0-based index of the active item while IN_PROGRESS
    items: tuple[InterviewItem, ...]
    started_at: str
    ended_at: str | None
    partial: bool
