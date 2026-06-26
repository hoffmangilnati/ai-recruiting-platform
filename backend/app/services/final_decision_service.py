"""Final decision service: aggregate all stages and route the band (SPEC 7.6).

``finalize`` gathers the screening report and the two interview evaluations,
computes per-stage scores + inter-agent agreement, runs the deterministic
decision engine, persists a ``FinalDecision`` and drives the Candidate Lifecycle:
strong -> Accepted (auto), fail -> Rejected (auto), borderline -> Final Human
Review Pending (HITL #3). ``record_human_decision`` resolves a borderline case
from an admin's explicit accept/reject (SPEC decision 2). Inputs are never
mutated; reuses the shared pipeline singletons as the source of truth.
"""
from dataclasses import replace
from datetime import datetime, timezone

from app.domain.decision import FinalDecision, HumanDecision
from app.domain.evaluation import SCORE_MAX, SCORE_MIN
from app.repositories.decision_repository import (
    InMemoryFinalDecisionRepository,
    InMemoryHumanDecisionRepository,
)
from app.repositories.factory import (
    make_final_decision_repo,
    make_human_decision_repo,
)
from app.services.application_service import application_service
from app.services.audit_service import audit_service
from app.services.blueprint_service import blueprint_service
from app.services.decision_engine import (
    DECIDED_HUMAN,
    OUTCOME_ACCEPTED,
    OUTCOME_BORDERLINE,
    OUTCOME_REJECTED,
    aggregate_final,
)
from app.services.interview_evaluation_service import interview_evaluation_service
from app.services.interview_service import interview_service
from app.services.screening_service import screening_service

# Candidate Lifecycle statuses driven here (SPEC appendix א').
FINAL_DECISION_PENDING = "Final Decision Pending"
FINAL_HUMAN_REVIEW_PENDING = "Final Human Review Pending"
ACCEPTED = "Accepted"
REJECTED = "Rejected"

_SCORE_RANGE = SCORE_MAX - SCORE_MIN


class FinalDecisionError(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _stage_from_evaluations(evaluations: list) -> tuple[float | None, float, bool]:
    """A stage's score (mean of the two agents), agreement, and partial flag."""
    if not evaluations:
        return None, 1.0, False
    scores = [e.overall_score for e in evaluations]
    mean = sum(scores) / len(scores)
    # Confidence = inter-agent agreement (SPEC 7.6 step 6).
    agreement = (
        1 - abs(scores[0] - scores[1]) / _SCORE_RANGE if len(scores) >= 2 else 1.0
    )
    partial = any(e.partial for e in evaluations)
    return mean, agreement, partial


class FinalDecisionService:
    def __init__(
        self,
        finals: InMemoryFinalDecisionRepository,
        humans: InMemoryHumanDecisionRepository,
    ) -> None:
        self._finals = finals
        self._humans = humans

    def finalize(self, application_id: str) -> FinalDecision:
        application = application_service.get_application(application_id)
        if application is None:
            raise FinalDecisionError("application not found")

        version = blueprint_service.get_active_blueprint(application.job_id)
        payload = version.payload if version is not None else {}
        evaluation = payload.get("evaluation", {})
        stage_weights = (
            evaluation.get("stage_weights", {}) if isinstance(evaluation, dict) else {}
        )
        thresholds = payload.get("thresholds", {})

        application_service.set_status(application_id, FINAL_DECISION_PENDING)

        stage_scores: dict[str, float] = {}
        stage_confidences: dict[str, float] = {}
        partial = False
        hard_gate_failed = False

        report = screening_service.get_report(application_id)
        if report is not None:
            stage_scores["screening"] = report.total_score
            stage_confidences["screening"] = report.confidence
            partial = partial or report.partial
            missing = set(report.hr.missing_must) | set(report.senior.missing_must)
            hard_gate_failed = bool(missing) and bool(
                thresholds.get("hard_gate_blocks_interview", True)
            )

        for stage in ("first", "executive"):
            interview = interview_service.get_by_application_and_stage(
                application_id, stage
            )
            if interview is None:
                continue
            evals = interview_evaluation_service.get_evaluations(interview.id)
            score, agreement, stage_partial = _stage_from_evaluations(evals)
            if score is not None:
                stage_scores[stage] = score
                stage_confidences[stage] = agreement
                partial = partial or stage_partial or interview.partial

        result = aggregate_final(
            stage_scores,
            stage_confidences,
            stage_weights,
            thresholds,
            hard_gate_failed=hard_gate_failed,
            partial_info=partial,
        )

        decision = FinalDecision(
            application_id=application_id,
            outcome=result["outcome"],
            decided_by=result["decided_by"],
            final_score=result["final_score"],
            confidence=result["confidence"],
            partial_info=result["partial_info"],
            reason_codes=[],
            summary={
                "stage_scores": stage_scores,
                "stage_confidences": stage_confidences,
            },
            created_at=_now(),
        )
        saved = self._finals.save(decision)
        self._apply_outcome_status(application_id, result["outcome"])

        audit_service.record(
            application_id,
            "final",
            "final_decision",
            detail={
                "outcome": result["outcome"],
                "decided_by": result["decided_by"],
                "final_score": result["final_score"],
                "confidence": result["confidence"],
                "partial_info": result["partial_info"],
                "stage_scores": stage_scores,
            },
        )
        return saved

    def record_human_decision(
        self, application_id: str, decision: str, admin_id: str | None = None
    ) -> FinalDecision:
        if decision not in ("accept", "reject"):
            raise FinalDecisionError("decision must be 'accept' or 'reject'")
        existing = self._finals.get_by_application(application_id)
        if existing is None:
            raise FinalDecisionError("no final decision to review")
        if existing.outcome != OUTCOME_BORDERLINE:
            raise FinalDecisionError("final decision is not awaiting human review")

        self._humans.add(
            HumanDecision(
                application_id=application_id,
                stage="final",
                decision=decision,
                admin_id=admin_id,
                at=_now(),
            )
        )
        outcome = OUTCOME_ACCEPTED if decision == "accept" else OUTCOME_REJECTED
        saved = self._finals.save(
            replace(existing, outcome=outcome, decided_by=DECIDED_HUMAN)
        )
        self._apply_outcome_status(application_id, outcome)

        audit_service.record(
            application_id,
            "final",
            "human_decision",
            detail={"decision": decision, "admin_id": admin_id, "outcome": outcome},
        )
        return saved

    def get_final_decision(self, application_id: str) -> FinalDecision | None:
        return self._finals.get_by_application(application_id)

    def get_human_decisions(self, application_id: str) -> list[HumanDecision]:
        return self._humans.list_by_application(application_id)

    @staticmethod
    def _apply_outcome_status(application_id: str, outcome: str) -> None:
        if outcome == OUTCOME_ACCEPTED:
            application_service.set_status(application_id, ACCEPTED)
        elif outcome == OUTCOME_REJECTED:
            application_service.set_status(application_id, REJECTED)
        else:  # borderline -> a human decides (HITL #3)
            application_service.set_status(application_id, FINAL_HUMAN_REVIEW_PENDING)


# Shared module-level singleton (Postgres when DATABASE_URL is set, else in-memory).
final_decision_service = FinalDecisionService(
    make_final_decision_repo(), make_human_decision_repo()
)
