"""Interview evaluation engines for Crew #2 / #3 (SPEC 6, 7.3, 7.4, 7.5).

After an interview is delivered, its stage's two equal-weight agents evaluate the
answers against the blueprint rubrics. The shared question is scored by BOTH
agents from their two angles (SPEC 7.5). Stage → agents:

* ``first``     → HR Interviewer + Senior Professional Interviewer.
* ``executive`` → Hiring Manager + Executive / Director.

Two interchangeable implementations behind one ``InterviewEngine``:

* ``FakeInterviewEngine`` — DEFAULT, deterministic (tests/dev): scores from the
  presence and richness of each answer; identical input → identical output.
* ``RealCrewInterviewEngine`` — production; lazily imports crewai/anthropic so
  this module imports without them and is never exercised by the test suite.

Anti-bias (SPEC section 0): evaluation is on professional fit only; the real
agents' prompts forbid using any protected attribute.
"""
from abc import ABC, abstractmethod

from app.domain.evaluation import SCORE_MAX, SCORE_MIN, AgentEvaluation, RubricScore
from app.domain.interview import Interview
from app.services.llm_common import (
    ANTI_BIAS_RULE,
    UNTRUSTED_DATA_NOTICE,
    call_with_retries,
    resolve_api_key,
    resolve_max_retries,
    resolve_model,
    resolve_timeout_seconds,
    sanitize_context_for_llm,
)

# Stage -> the two equal-weight agents (name, display role) and the crew name.
STAGE_AGENTS = {
    "first": (
        ("hr", "HR Interviewer Agent"),
        ("senior", "Senior Professional Interviewer Agent"),
    ),
    "executive": (
        ("manager", "Hiring Manager Agent"),
        ("executive", "Executive / Director Agent"),
    ),
}
STAGE_CREW = {"first": "first_interview", "executive": "executive_interview"}


def _clamp(value: float) -> float:
    return max(SCORE_MIN, min(SCORE_MAX, value))


def _agent_items(interview: Interview, agent_name: str) -> list:
    # An agent evaluates the questions it owns plus the shared question (SPEC 7.5).
    return [
        item
        for item in interview.items
        if item.owner_agent == agent_name or item.owner_agent == "shared"
    ]


class InterviewEngine(ABC):
    """Runs a stage's two independent agents over a delivered interview."""

    @abstractmethod
    def evaluate(
        self, interview: Interview, shared_context: dict
    ) -> tuple[AgentEvaluation, AgentEvaluation]:
        ...


class FakeInterviewEngine(InterviewEngine):
    """Deterministic engine: scores each answer from its presence and richness."""

    def evaluate(
        self, interview: Interview, shared_context: dict
    ) -> tuple[AgentEvaluation, AgentEvaluation]:
        (name_a, _), (name_b, _) = STAGE_AGENTS[interview.stage]
        crew = STAGE_CREW[interview.stage]
        return (
            self._eval_agent(name_a, crew, interview),
            self._eval_agent(name_b, crew, interview),
        )

    def _eval_agent(
        self, agent_name: str, crew: str, interview: Interview
    ) -> AgentEvaluation:
        items = _agent_items(interview, agent_name)
        scores = [self._score_item(item) for item in items]
        overall = (
            round(sum(s.score for s in scores) / len(scores), 2)
            if scores
            else SCORE_MIN
        )
        answered = sum(1 for item in items if item.answered)
        partial = answered < len(items)
        confidence = round(answered / len(items), 2) if items else 0.0
        return AgentEvaluation(
            agent_name=agent_name,
            crew_name=crew,
            stage=interview.stage,
            overall_score=overall,
            reasoning=(
                f"{agent_name} evaluated {answered}/{len(items)} answered "
                f"question(s) in the {interview.stage} interview."
            ),
            confidence=confidence,
            partial=partial,
            rubric_scores=scores,
            reason_codes=["NO_ANSWER"] if partial else ["INTERVIEW_OK"],
        )

    @staticmethod
    def _score_item(item) -> RubricScore:
        if not item.answered:
            return RubricScore(
                blueprint_question_id=item.blueprint_question_id,
                criterion_name="overall",
                score=SCORE_MIN,
                reasoning="No answer was provided within the time limit.",
                positive_indicators=[],
                negative_indicators=["no_answer"],
                quotes=[],
            )
        # Deterministic richness signal: more substantive answers score higher.
        words = len(item.answer_text.split())
        score = _clamp(2.0 + words // 5)
        return RubricScore(
            blueprint_question_id=item.blueprint_question_id,
            criterion_name="overall",
            score=score,
            reasoning=f"Answer provided ({words} words).",
            positive_indicators=["responded"],
            negative_indicators=[],
            quotes=[item.answer_text],
        )


class RealCrewInterviewEngine(InterviewEngine):
    """Production engine backed by the stage's two equal-weight CrewAI agents.

    crewai/anthropic are imported lazily inside ``evaluate`` so importing this
    module never requires them. Each agent receives the transcript + shared
    context, runs independently, and returns JSON parsed into an
    ``AgentEvaluation``. Not exercised by the test suite.
    """

    def __init__(
        self,
        model: str | None = None,
        api_key: str | None = None,
        timeout_seconds: int | None = None,
        max_retries: int | None = None,
    ) -> None:
        self._model = resolve_model(model)
        self._api_key = resolve_api_key(api_key)
        self._timeout_seconds = resolve_timeout_seconds(timeout_seconds)
        self._max_retries = resolve_max_retries(max_retries)

    def evaluate(
        self, interview: Interview, shared_context: dict
    ) -> tuple[AgentEvaluation, AgentEvaluation]:
        import json
        import os

        from crewai import Agent, Crew, Task

        if not self._api_key:
            raise RuntimeError("LLM_API_KEY is not configured")
        os.environ.setdefault("ANTHROPIC_API_KEY", self._api_key)
        llm = f"anthropic/{self._model}"
        (name_a, role_a), (name_b, role_b) = STAGE_AGENTS[interview.stage]
        crew = STAGE_CREW[interview.stage]

        return (
            self._run(Agent, Crew, Task, json, llm, name_a, role_a, crew, interview, shared_context),
            self._run(Agent, Crew, Task, json, llm, name_b, role_b, crew, interview, shared_context),
        )

    def _run(
        self, Agent, Crew, Task, json, llm, name, role, crew, interview, shared_context
    ) -> AgentEvaluation:
        items = _agent_items(interview, name)
        qa = [
            {
                "question": item.text,
                "owner_agent": item.owner_agent,
                "answer": item.answer_text if item.answered else None,
            }
            for item in items
        ]
        context = sanitize_context_for_llm(shared_context)
        # resume_text/transcript/answers are candidate-authored; everything
        # else left in context (job, criteria, rubrics, blueprint) is
        # admin-authored and stays outside the untrusted-data delimiter.
        untrusted = {
            "answers": qa,
            "resume_text": context.pop("resume_text", ""),
            "transcript": context.pop("transcript", ""),
        }

        def build_and_run():
            # Rebuilt fresh per attempt so a retry never reuses a failed run's state.
            agent = Agent(
                role=role,
                goal="Evaluate the candidate's interview answers against the rubric.",
                backstory=f"You are an impartial {role} for Crew evaluation. " + ANTI_BIAS_RULE,
                llm=llm,
                verbose=False,
                max_execution_time=self._timeout_seconds,
            )
            task = Task(
                description=(
                    "Evaluate the answers strictly on professional fit using the "
                    "rubric. " + ANTI_BIAS_RULE + " " + UNTRUSTED_DATA_NOTICE
                    + " Return ONLY a JSON object with keys: "
                    "overall_score (1-5 number), reasoning (string), confidence (0-1 "
                    "number), reason_codes (list), rubric_scores (list of objects with "
                    "blueprint_question_id, criterion_name, score (1-5), reasoning, "
                    "positive_indicators (list), negative_indicators (list), quotes "
                    "(list)).\n\n"
                    f"Context (job, requirements, rubric):\n"
                    f"{json.dumps(context, ensure_ascii=False)}\n\n"
                    f"Candidate answers, resume, and transcript:\n<CANDIDATE_INPUT>\n"
                    f"{json.dumps(untrusted, ensure_ascii=False)}\n</CANDIDATE_INPUT>"
                ),
                expected_output="A single JSON object matching the requested keys.",
                agent=agent,
            )
            run_crew = Crew(agents=[agent], tasks=[task], verbose=False)
            return run_crew.kickoff()

        result = call_with_retries(build_and_run, self._max_retries)
        return self._parse(name, crew, interview.stage, str(result), json, items)

    @staticmethod
    def _parse(name, crew, stage, raw, json, items) -> AgentEvaluation:
        try:
            data = json.loads(raw[raw.index("{") : raw.rindex("}") + 1])
        except (ValueError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"{name} agent returned unparseable JSON") from exc
        scores = [
            RubricScore(
                blueprint_question_id=str(s.get("blueprint_question_id", "")),
                criterion_name=str(s.get("criterion_name", "overall")),
                score=_clamp(float(s.get("score", SCORE_MIN))),
                reasoning=str(s.get("reasoning", "")),
                positive_indicators=list(s.get("positive_indicators", [])),
                negative_indicators=list(s.get("negative_indicators", [])),
                quotes=list(s.get("quotes", [])),
            )
            for s in data.get("rubric_scores", [])
        ]
        partial = any(not item.answered for item in items)
        return AgentEvaluation(
            agent_name=name,
            crew_name=crew,
            stage=stage,
            overall_score=_clamp(float(data.get("overall_score", SCORE_MIN))),
            reasoning=str(data.get("reasoning", "")),
            confidence=float(data.get("confidence", 0.0)),
            partial=partial,
            rubric_scores=scores,
            reason_codes=list(data.get("reason_codes", [])),
        )
