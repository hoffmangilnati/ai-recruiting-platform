"""Job Blueprint domain dataclasses (SPEC sections 8, 9).

The Blueprint is the frozen-per-version source of truth for a job's
recruiting process. It is persisted later as a jsonb dict; these
frozen dataclasses describe that payload's shape.
"""
from dataclasses import dataclass

# Interview stages that may carry questions (screening has none).
INTERVIEW_STAGES = ("first", "executive")

# Agents that may own a question.
OWNER_AGENTS = ("hr", "senior", "manager", "executive", "shared")


@dataclass(frozen=True)
class Identity:
    title: str
    professional_domain: str
    seniority_level: str
    difficulty_level: str
    role_purpose: str
    description: str
    responsibilities: list[str]


@dataclass(frozen=True)
class Requirements:
    must_have: list[str]
    nice_to_have: list[str]
    years_experience: int
    technologies: list[str]
    tools: list[str]
    hard_skills: list[str]
    soft_skills: list[str]


@dataclass(frozen=True)
class Criterion:
    name: str
    description: str
    weight: float


@dataclass(frozen=True)
class StageWeights:
    screening: float
    first: float
    executive: float


@dataclass(frozen=True)
class Evaluation:
    criteria: list[Criterion]
    stage_weights: StageWeights


@dataclass(frozen=True)
class Question:
    id: str
    stage: str  # one of INTERVIEW_STAGES
    owner_agent: str  # one of OWNER_AGENTS
    text: str
    rubric_id: str


@dataclass(frozen=True)
class RubricLevel:
    description: str
    weak_example: str
    strong_example: str


@dataclass(frozen=True)
class Rubric:
    id: str
    name: str
    description: str
    weight: float
    question_type: str
    evaluation_type: str
    positive_indicators: list[str]
    negative_indicators: list[str]
    levels: dict[int, RubricLevel]  # keys 1..5
    min_passing_score: float
    recommended_score: float


@dataclass(frozen=True)
class Thresholds:
    pass_threshold: float
    strong_threshold: float
    hard_gate_blocks_interview: bool


@dataclass(frozen=True)
class ReasonCode:
    code: str
    description: str
    category: str


@dataclass(frozen=True)
class Blueprint:
    identity: Identity
    requirements: Requirements
    evaluation: Evaluation
    questions: list[Question]
    rubrics: list[Rubric]
    thresholds: Thresholds
    reason_codes: list[ReasonCode]
