"""Candidate message generator (SPEC 4, 18, decision 4).

Deterministic, template-based Hebrew accept/reject messages. Chosen over a free
LLM generation on purpose: messages must be professional, non-discriminatory,
and must NEVER expose internal scores, reason codes, or sensitive decision logic
(SPEC 18) — a fixed template guarantees that and is fully testable. The message
is keyed only on the outcome, the candidate's name, and the job title (all
professional/identifying-of-the-application data, no protected attributes).
"""
from app.domain.message import MESSAGE_ACCEPT, MESSAGE_REJECT


def _greeting(candidate_name: str | None) -> str:
    name = (candidate_name or "").strip()
    return f"שלום {name}," if name else "שלום,"


def _role(job_title: str | None) -> str:
    title = (job_title or "").strip()
    return f"למשרת {title}" if title else "למשרה"


def generate_message(
    outcome_type: str, candidate_name: str | None, job_title: str | None
) -> str:
    """Return the message body for an accept/reject outcome.

    Never includes scores, reason codes, or any protected attribute (SPEC 18).
    """
    greeting = _greeting(candidate_name)
    role = _role(job_title)

    if outcome_type == MESSAGE_ACCEPT:
        return (
            f"{greeting}\n\n"
            f"שמחנו להודיע לך שלאחר תהליך המיון {role} החלטנו להתקדם איתך. "
            "ניצור איתך קשר בקרוב לתיאום השלבים הבאים.\n\n"
            "בברכה,\nצוות הגיוס"
        )
    if outcome_type == MESSAGE_REJECT:
        return (
            f"{greeting}\n\n"
            f"תודה על התעניינותך {role} ועל הזמן שהשקעת בתהליך המיון. "
            "לאחר בחינה מקצועית של מועמדותך החלטנו שלא להמשיך עמה בשלב זה. "
            "אנו מאחלים לך הצלחה רבה בהמשך הדרך.\n\n"
            "בברכה,\nצוות הגיוס"
        )
    raise ValueError(f"unknown message type '{outcome_type}'")
