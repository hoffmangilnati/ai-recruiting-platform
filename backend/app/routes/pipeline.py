"""Pipeline orchestration endpoints (SPEC 2.1, 12).

* POST /api/applications/<id>/advance — candidate-facing: run every automatic
  step until the next one needs the candidate (a live interview) or the process
  is terminal. Idempotent; the stateless frontend calls it after each step.

* Internal granular hooks (SPEC 12 "Internal" group), useful for ops/retry:
  POST /internal/pipeline/screen, /evaluate-interview, /finalize.
"""
from flask import Blueprint, jsonify, request

from app.services.final_decision_service import FinalDecisionError, final_decision_service
from app.services.interview_evaluation_service import (
    InterviewEvaluationError,
    interview_evaluation_service,
)
from app.services.orchestration_service import OrchestrationError, orchestration_service
from app.services.screening_service import ScreeningError, screening_service

pipeline_bp = Blueprint("pipeline", __name__)


@pipeline_bp.post("/api/applications/<application_id>/advance")
def advance(application_id):
    try:
        state = orchestration_service.advance(application_id)
    except OrchestrationError as exc:
        return jsonify({"errors": [exc.message]}), 404
    return jsonify(state), 200


@pipeline_bp.post("/internal/pipeline/screen")
def screen():
    application_id = (request.get_json(silent=True) or {}).get("application_id", "")
    try:
        report = screening_service.run_screening(application_id)
    except ScreeningError as exc:
        return jsonify({"errors": [exc.message]}), 400
    return jsonify({"application_id": report.application_id, "recommendation": report.recommendation}), 200


@pipeline_bp.post("/internal/pipeline/evaluate-interview")
def evaluate_interview():
    interview_id = (request.get_json(silent=True) or {}).get("interview_id", "")
    try:
        evaluations = interview_evaluation_service.evaluate_interview(interview_id)
    except InterviewEvaluationError as exc:
        return jsonify({"errors": [exc.message]}), 400
    return jsonify({"interview_id": interview_id, "agents": [e.agent_name for e in evaluations]}), 200


@pipeline_bp.post("/internal/pipeline/finalize")
def finalize():
    application_id = (request.get_json(silent=True) or {}).get("application_id", "")
    try:
        decision = final_decision_service.finalize(application_id)
    except FinalDecisionError as exc:
        return jsonify({"errors": [exc.message]}), 400
    return jsonify({"application_id": application_id, "outcome": decision.outcome}), 200
