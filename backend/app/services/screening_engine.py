"""Screening engines for Crew #1 (SPEC 6, 7.2).

Two equal-weight agents — HR and Senior Professional — each receive the full
Shared Context and run independently (no agent sees the other), so confidence
reflects inter-agent agreement (SPEC decision 10). Each returns a structured
``AgentScreening``.

Two interchangeable implementations behind one ``ScreeningEngine`` interface:

* ``FakeScreeningEngine`` — the DEFAULT, deterministic engine used by tests and
  dev. Same input always yields the same output; no LLM, no randomness.
* ``RealCrewScreeningEngine`` — the production engine. It lazily imports crewai
  and anthropic inside its methods so this module imports fine without them
  installed, and is never exercised by the test suite.

Anti-bias (SPEC section 0): screening evaluates professional fit only. The real
agents' system prompts forbid using age, gender, religion, nationality, origin,
family/medical status, disability, pregnancy, or any protected attribute.
"""
from abc import ABC, abstractmethod

from app.domain.screening import (
    RECOMMEND_CONTINUE,
    RECOMMEND_REJECT,
    SCORE_MAX,
    SCORE_MIN,
    AgentScreening,
)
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


class ScreeningEngine(ABC):
    """Runs Crew #1's two independent agents over a shared context."""

    @abstractmethod
    def screen(
        self, shared_context: dict
    ) -> tuple[AgentScreening, AgentScreening]:
        """Return (hr, senior) screenings for the given shared context."""
        ...


def _clamp_score(value: float) -> float:
    return max(SCORE_MIN, min(SCORE_MAX, value))


def _found_must_have(must_have: list[str], resume_text: str) -> tuple[list[str], list[str]]:
    """Split must-haves into (found, missing) by case-insensitive substring."""
    haystack = resume_text.lower()
    found: list[str] = []
    missing: list[str] = []
    for item in must_have:
        text = str(item).strip()
        if text and text.lower() in haystack:
            found.append(text)
        else:
            missing.append(text)
    return found, missing


class FakeScreeningEngine(ScreeningEngine):
    """Deterministic engine: scores from must-have coverage in the resume.

    Each agent's score is derived from the fraction of must-have items whose
    text appears (case-insensitive substring) in the resume. The HR and Senior
    agents weight that coverage slightly differently but both are fully
    deterministic: identical input always yields identical output.
    """

    def screen(
        self, shared_context: dict
    ) -> tuple[AgentScreening, AgentScreening]:
        must_have = [str(m) for m in shared_context.get("must_have", [])]
        resume_text = shared_context.get("resume_text", "") or ""
        found, missing = _found_must_have(must_have, resume_text)

        coverage = (len(found) / len(must_have)) if must_have else 1.0

        hr = self._agent_screening("hr", coverage, found, missing, weight=0.0)
        senior = self._agent_screening(
            "senior", coverage, found, missing, weight=0.25
        )
        return hr, senior

    @staticmethod
    def _agent_screening(
        agent: str,
        coverage: float,
        found: list[str],
        missing: list[str],
        weight: float,
    ) -> AgentScreening:
        # Map coverage (0..1) onto the 1..5 scale, nudged per agent so the two
        # scores differ deterministically (drives the confidence signal later).
        raw = SCORE_MIN + coverage * (SCORE_MAX - SCORE_MIN) + weight
        score = round(_clamp_score(raw), 2)
        recommendation = (
            RECOMMEND_CONTINUE if score >= 3 else RECOMMEND_REJECT
        )
        # Higher coverage => more agreement-worthy => higher confidence.
        confidence = round(0.5 + coverage * 0.5, 2)
        return AgentScreening(
            agent=agent,
            score=score,
            strengths=list(found),
            weaknesses=list(missing),
            gaps=list(missing),
            missing_must=list(missing),
            risks=[f"missing must-have: {m}" for m in missing],
            reason_codes=["MUST_HAVE_GAP"] if missing else ["MUST_HAVE_MET"],
            recommendation=recommendation,
            explanation=(
                f"{agent} screening: {len(found)}/{len(found) + len(missing)} "
                f"must-have requirements found in resume."
            ),
            confidence=confidence,
            quotes=list(found),
        )


class RealCrewScreeningEngine(ScreeningEngine):
    """Production engine backed by two equal-weight CrewAI agents.

    crewai and anthropic are imported lazily inside ``screen`` so importing this
    module never requires them. The two agents receive the full shared context,
    run independently, and each return JSON parsed into an ``AgentScreening``.
    Not exercised by the test suite (no credentials/packages in this phase).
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

    def screen(
        self, shared_context: dict
    ) -> tuple[AgentScreening, AgentScreening]:
        # Lazy imports: this module must import without crewai/anthropic present.
        import json
        import os

        from crewai import Agent, Crew, Task

        if not self._api_key:
            raise RuntimeError("LLM_API_KEY is not configured")
        os.environ.setdefault("ANTHROPIC_API_KEY", self._api_key)
        llm = f"anthropic/{self._model}"
        context = sanitize_context_for_llm(shared_context)

        hr = self._run_agent(
            Agent,
            Crew,
            Task,
            json,
            llm,
            role="HR Screening Agent",
            goal=(
                "Assess overall fit, resume quality, employment continuity, "
                "communication and motivation indicators, gaps, and initial "
                "coverage of the must-have requirements."
            ),
            backstory="You are an impartial HR screener for Crew #1. " + ANTI_BIAS_RULE,
            name="hr",
            context=context,
        )
        senior = self._run_agent(
            Agent,
            Crew,
            Task,
            json,
            llm,
            role="Senior Professional Screening Agent",
            goal=(
                "Analyze professional experience, technological fit, projects, "
                "depth of knowledge, coverage of the must-have requirements, and "
                "potential for success."
            ),
            backstory=(
                "You are an impartial senior professional screener for Crew #1. "
                + ANTI_BIAS_RULE
            ),
            name="senior",
            context=context,
        )
        return hr, senior

    def _run_agent(
        self, Agent, Crew, Task, json, llm, role, goal, backstory, name: str, context: dict
    ) -> AgentScreening:
        resume_text = context.get("resume_text", "")
        rest = {k: v for k, v in context.items() if k != "resume_text"}

        def build_and_run():
            # Each agent runs in its own single-agent crew so neither sees the
            # other's output (independent, equal-weight; SPEC 6, 7.2). Rebuilt
            # fresh per attempt so a retry never reuses a failed run's state.
            agent = Agent(
                role=role,
                goal=goal,
                backstory=backstory,
                llm=llm,
                verbose=False,
                max_execution_time=self._timeout_seconds,
            )
            task = Task(
                description=(
                    "Screen this candidate strictly on professional fit using the "
                    "context and resume below. " + ANTI_BIAS_RULE + " "
                    + UNTRUSTED_DATA_NOTICE + " Return ONLY a JSON object with keys: "
                    "score (1-5 number), strengths (list), weaknesses (list), gaps "
                    "(list), missing_must (list), risks (list), reason_codes (list), "
                    "recommendation ('continue' or 'reject'), explanation (string), "
                    "confidence (0-1 number), quotes (list of verbatim resume "
                    "excerpts).\n\n"
                    f"Context (job, requirements, rubric):\n"
                    f"{json.dumps(rest, ensure_ascii=False)}\n\n"
                    f"Resume:\n<CANDIDATE_INPUT>\n{resume_text}\n</CANDIDATE_INPUT>"
                ),
                expected_output="A single JSON object matching the requested keys.",
                agent=agent,
            )
            crew = Crew(agents=[agent], tasks=[task], verbose=False)
            return crew.kickoff()

        result = call_with_retries(build_and_run, self._max_retries)
        return self._parse(name, str(result), json)

    @staticmethod
    def _parse(agent: str, raw: str, json) -> AgentScreening:
        try:
            data = json.loads(raw[raw.index("{"): raw.rindex("}") + 1])
        except (ValueError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"{agent} agent returned unparseable JSON") from exc
        score = _clamp_score(float(data.get("score", SCORE_MIN)))
        recommendation = data.get("recommendation")
        if recommendation not in (RECOMMEND_CONTINUE, RECOMMEND_REJECT):
            recommendation = (
                RECOMMEND_CONTINUE if score >= 3 else RECOMMEND_REJECT
            )
        return AgentScreening(
            agent=agent,
            score=score,
            strengths=list(data.get("strengths", [])),
            weaknesses=list(data.get("weaknesses", [])),
            gaps=list(data.get("gaps", [])),
            missing_must=list(data.get("missing_must", [])),
            risks=list(data.get("risks", [])),
            reason_codes=list(data.get("reason_codes", [])),
            recommendation=recommendation,
            explanation=str(data.get("explanation", "")),
            confidence=float(data.get("confidence", 0.0)),
            quotes=list(data.get("quotes", [])),
        )
