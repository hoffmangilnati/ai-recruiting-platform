"""Screening domain dataclasses (SPEC sections 6, 7.2, 9, 11).

Crew #1 runs two equal-weight agents independently (no agent sees the
other) so confidence reflects inter-agent agreement (SPEC decisions 10).
Each agent returns a structured ``AgentScreening``; the deterministic
decision engine combines the two into a ``ScreeningReport``. These frozen
dataclasses describe ``screening_reports`` rows persisted later in Postgres.

Anti-bias (SPEC section 0): screening evaluates professional fit only; no
protected attribute ever enters these scores or reason codes.
"""
from dataclasses import dataclass

# Rubric scale (SPEC section 9): 1=Very Weak .. 5=Excellent.
SCORE_MIN = 1.0
SCORE_MAX = 5.0

# Per-agent screening recommendation (SPEC 7.2).
RECOMMEND_CONTINUE = "continue"
RECOMMEND_REJECT = "reject"


@dataclass(frozen=True)
class AgentScreening:
    agent: str  # "hr" or "senior"
    score: float  # SCORE_MIN..SCORE_MAX
    strengths: list[str]
    weaknesses: list[str]
    gaps: list[str]
    missing_must: list[str]
    risks: list[str]
    reason_codes: list[str]
    recommendation: str  # RECOMMEND_CONTINUE or RECOMMEND_REJECT
    explanation: str
    confidence: float
    quotes: list[str]


@dataclass(frozen=True)
class ScreeningReport:
    application_id: str
    hr: AgentScreening
    senior: AgentScreening
    total_score: float
    recommendation: str  # RECOMMEND_CONTINUE or RECOMMEND_REJECT
    confidence: float
    partial: bool
    created_at: str
