"""Candidate interview endpoints (SPEC 12, 16).

The stateless candidate frontend drives the chat by polling these: it shows the
current question + remaining time, submits an answer, or reports its local timer
hitting zero. The server is authoritative for the timer (SPEC 16) — every call
re-evaluates deadlines, so a refresh restores the true state and a late answer is
never accepted. No login (SPEC decision 7); the random interview id is the key.
"""
from flask import Blueprint, jsonify, request

from app.services.interview_service import interview_service, served_transcript

interviews_bp = Blueprint("interviews", __name__)


@interviews_bp.get("/api/interviews/<interview_id>/next-question")
def next_question(interview_id):
    state = interview_service.get_current(interview_id)
    if state is None:
        return jsonify({"errors": ["interview not found"]}), 404
    return jsonify(state), 200


@interviews_bp.get("/api/interviews/<interview_id>/transcript")
def get_transcript(interview_id):
    interview = interview_service.get_interview(interview_id)
    if interview is None:
        return jsonify({"errors": ["interview not found"]}), 404
    return jsonify({"transcript": served_transcript(interview)}), 200


@interviews_bp.post("/api/interviews/<interview_id>/answers")
def submit_answer(interview_id):
    body = request.get_json(silent=True) or {}
    state = interview_service.submit_answer(interview_id, str(body.get("answer_text", "")))
    if state is None:
        return jsonify({"errors": ["interview not found"]}), 404
    return jsonify(state), 200


@interviews_bp.post("/api/interviews/<interview_id>/timeout")
def timeout(interview_id):
    state = interview_service.timeout(interview_id)
    if state is None:
        return jsonify({"errors": ["interview not found"]}), 404
    return jsonify(state), 200
