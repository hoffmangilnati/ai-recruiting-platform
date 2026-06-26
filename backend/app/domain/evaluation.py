"""Interview evaluation domain dataclasses (SPEC 7.3, 7.4, 9, 11).

After an interview is delivered, each stage's two equal-weight agents evaluate
the answers against the blueprint rubrics. Every answer gets ``RubricScore``s
(score 1-5 backed by quotes), and each agent returns one ``AgentEvaluation`` for
the stage. The shared question is scored by both agents from their two angles
(SPEC 7.5). These describe the ``agent_evaluations`` / ``rubric_scores`` rows
persisted later in Postgres.

Anti-bias (SPEC section 0): evaluation is on professional fit only; protected
attributes never enter a score, reasoning or reason code.
"""
from dataclasses import dataclass

SCORE_MIN = 1.0
SCORE_MAX = 5.0


@dataclass(frozen=True)
class RubricScore:
    blueprint_question_id: str
    criterion_name: str
    score: float  # SCORE_MIN..SCORE_MAX
    reasoning: str
    positive_indicators: list[str]
    negative_indicators: list[str]
    quotes: list[str]


@dataclass(frozen=True)
class AgentEvaluation:
    agent_name: str  # "hr" | "senior" | "manager" | "executive"
    crew_name: str  # "first_interview" | "executive_interview"
    stage: str  # INTERVIEW_STAGES value
    overall_score: float  # weighted mean of this agent's rubric scores
    reasoning: str
    confidence: float
    partial: bool  # any No Answer fed into this evaluation
    rubric_scores: list[RubricScore]
    reason_codes: list[str]
