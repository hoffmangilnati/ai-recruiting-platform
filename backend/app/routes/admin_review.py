"""Admin Final Review endpoints (SPEC 4.7, 7.6, 12, decision 2).

Open this phase. TODO(auth): require admin authentication before P7 hardening.

* GET  /api/admin/applications/<id>/final-review — the full review bundle:
  candidate + application, screening report, both interview transcripts and
  their agent evaluations, and the final decision (score/band/confidence).
* POST /api/admin/applications/<id>/decision — the human (HITL #3) call on a
  borderline candidate: body {"decision": "accept" | "reject"}.

Anti-bias (SPEC section 0): surfaces professional-fit data only.
"""
from flask import Blueprint, jsonify, request

from app.services.application_service import application_service
from app.services.blueprint_service import blueprint_service
from app.services.final_decision_service import FinalDecisionError, final_decision_service
from app.services.interview_evaluation_service import interview_evaluation_service
from app.services.interview_service import interview_service, transcript
from app.services.message_service import message_service
from app.services.screening_service import screening_service

admin_review_bp = Blueprint("admin_review", __name__)


def _job_title(job_id: str) -> str | None:
    job = blueprint_service.get_job(job_id)
    return job.title if job is not None else None


def _rubric_score_dict(score) -> dict:
    return {
        "blueprint_question_id": score.blueprint_question_id,
        "criterion_name": score.criterion_name,
        "score": score.score,
        "reasoning": score.reasoning,
        "positive_indicators": score.positive_indicators,
        "negative_indicators": score.negative_indicators,
        "quotes": score.quotes,
    }


def _evaluation_dict(ev) -> dict:
    return {
        "agent_name": ev.agent_name,
        "crew_name": ev.crew_name,
        "stage": ev.stage,
        "overall_score": ev.overall_score,
        "reasoning": ev.reasoning,
        "confidence": ev.confidence,
        "partial": ev.partial,
        "reason_codes": ev.reason_codes,
        "rubric_scores": [_rubric_score_dict(s) for s in ev.rubric_scores],
    }


def _interview_dict(interview) -> dict:
    evaluations = interview_evaluation_service.get_evaluations(interview.id)
    return {
        "id": interview.id,
        "stage": interview.stage,
        "status": interview.status,
        "partial": interview.partial,
        "transcript": transcript(interview),
        "evaluations": [_evaluation_dict(e) for e in evaluations],
    }


def _screening_dict(report) -> dict | None:
    if report is None:
        return None
    return {
        "hr_score": report.hr.score,
        "senior_score": report.senior.score,
        "total_score": report.total_score,
        "recommendation": report.recommendation,
        "confidence": report.confidence,
        "partial": report.partial,
    }


def _message_dict(message) -> dict | None:
    if message is None:
        return None
    return {
        "type": message.type,
        "body": message.body,
        "status": message.status,
        "sent_by": message.sent_by,
        "sent_at": message.sent_at,
    }


def _final_dict(decision) -> dict | None:
    if decision is None:
        return None
    return {
        "outcome": decision.outcome,
        "decided_by": decision.decided_by,
        "final_score": decision.final_score,
        "confidence": decision.confidence,
        "partial_info": decision.partial_info,
        "reason_codes": decision.reason_codes,
        "summary": decision.summary,
    }


@admin_review_bp.get("/api/admin/applications/<application_id>/final-review")
def final_review(application_id):
    application = application_service.get_application(application_id)
    if application is None:
        return jsonify({"errors": ["application not found"]}), 404

    candidate = application_service._candidates.get(application.candidate_id)
    interviews = [
        _interview_dict(interview)
        for stage in ("first", "executive")
        if (interview := interview_service.get_by_application_and_stage(application_id, stage))
        is not None
    ]
    bundle = {
        "application": {
            "id": application.id,
            "status": application.status,
            "job_title": _job_title(application.job_id),
        },
        "candidate": {
            "id": candidate.id,
            "full_name": candidate.full_name,
            "email": candidate.email,
            "phone": candidate.phone,
        }
        if candidate is not None
        else None,
        "screening_report": _screening_dict(screening_service.get_report(application_id)),
        "interviews": interviews,
        "final_decision": _final_dict(
            final_decision_service.get_final_decision(application_id)
        ),
        "message": _message_dict(message_service.get_message(application_id)),
    }
    return jsonify(bundle), 200


@admin_review_bp.post("/api/admin/applications/<application_id>/decision")
def submit_decision(application_id):
    body = request.get_json(silent=True) or {}
    try:
        decision = final_decision_service.record_human_decision(
            application_id, str(body.get("decision", "")), admin_id=body.get("admin_id")
        )
    except FinalDecisionError as exc:
        return jsonify({"errors": [exc.message]}), 400
    return jsonify(_final_dict(decision)), 200
