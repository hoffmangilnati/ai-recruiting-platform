"""Postgres-backed interview and evaluation repositories (SPEC 7.3, 7.4, 11).

Mirrors the in-memory ``InMemoryInterviewRepository`` /
``InMemoryEvaluationRepository`` in ``app/repositories/interview_repository.py``:
same public methods, returning the same frozen ``Interview`` (with its
``InterviewItem`` tuple) and ``AgentEvaluation`` (with its ``RubricScore`` list)
dataclasses.

An ``Interview`` aggregate maps to one ``interviews`` row plus ordered
``interview_questions`` rows, each with one ``interview_answers`` row. The
interview is saved whole on every transition (the service rebuilds it
immutably): the questions/answers are deleted and re-inserted each save.
Stage evaluations live in ``agent_evaluations`` (interview_id set) with their
``rubric_scores``.
"""
from psycopg.types.json import Json

from app.db.connection import get_connection
from app.domain.evaluation import AgentEvaluation, RubricScore
from app.domain.interview import Interview, InterviewItem
from app.repositories.postgres.base import as_uuid, to_float, to_iso


def _to_interview(row, item_rows) -> Interview:
    items = tuple(
        InterviewItem(
            order=r[1],
            blueprint_question_id=r[0],
            owner_agent=r[2],
            text=r[3],
            rubric_id=r[4],
            served_at=to_iso(r[5]),
            answered=bool(r[6]) if r[6] is not None else False,
            answer_text=r[7] if r[7] is not None else "",
            time_spent_sec=r[8],
        )
        for r in item_rows
    )
    return Interview(
        id=str(row[0]),
        application_id=str(row[1]) if row[1] is not None else None,
        stage=row[2],
        status=row[3],
        current_index=row[4],
        items=items,
        started_at=to_iso(row[5]),
        ended_at=to_iso(row[6]),
        partial=row[7],
    )


class PgInterviewRepository:
    def save(self, interview: Interview) -> Interview:
        interview_uuid = as_uuid(interview.id)
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "insert into interviews "
                    "(id, application_id, stage, status, current_index, "
                    "started_at, ended_at, partial) "
                    "values (%s, %s, %s, %s, %s, %s::timestamptz, "
                    "%s::timestamptz, %s) "
                    "on conflict (id) do update set "
                    "status = excluded.status, "
                    "current_index = excluded.current_index, "
                    "ended_at = excluded.ended_at, "
                    "partial = excluded.partial, "
                    "started_at = excluded.started_at",
                    (
                        interview_uuid,
                        as_uuid(interview.application_id),
                        interview.stage,
                        interview.status,
                        interview.current_index,
                        interview.started_at,
                        interview.ended_at,
                        interview.partial,
                    ),
                )
                # Rebuild the ordered questions/answers wholesale (cascade drops
                # the answers tied to the removed questions).
                cur.execute(
                    "delete from interview_questions where interview_id = %s",
                    (interview_uuid,),
                )
                for item in interview.items:
                    cur.execute(
                        "insert into interview_questions "
                        "(id, interview_id, blueprint_question_id, "
                        "question_order, owner_agent, text, rubric_id, served_at) "
                        "values (gen_random_uuid(), %s, %s, %s, %s, %s, %s, "
                        "%s::timestamptz) returning id",
                        (
                            interview_uuid,
                            item.blueprint_question_id,
                            item.order,
                            item.owner_agent,
                            item.text,
                            item.rubric_id,
                            item.served_at,
                        ),
                    )
                    question_id = cur.fetchone()[0]
                    cur.execute(
                        "insert into interview_answers "
                        "(id, question_id, answer_text, answered, time_spent_sec) "
                        "values (gen_random_uuid(), %s, %s, %s, %s)",
                        (
                            question_id,
                            item.answer_text,
                            item.answered,
                            item.time_spent_sec,
                        ),
                    )
        return interview

    def get(self, interview_id: str) -> Interview | None:
        interview_uuid = as_uuid(interview_id)
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select id, application_id, stage, status, current_index, "
                    "started_at, ended_at, partial "
                    "from interviews where id = %s",
                    (interview_uuid,),
                )
                row = cur.fetchone()
                if row is None:
                    return None
                cur.execute(
                    "select q.blueprint_question_id, q.question_order, "
                    "q.owner_agent, q.text, q.rubric_id, q.served_at, "
                    "a.answered, a.answer_text, a.time_spent_sec "
                    "from interview_questions q "
                    "left join interview_answers a on a.question_id = q.id "
                    "where q.interview_id = %s order by q.question_order",
                    (interview_uuid,),
                )
                item_rows = cur.fetchall()
        return _to_interview(row, item_rows)

    def get_by_application_and_stage(
        self, application_id: str, stage: str
    ) -> Interview | None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select id from interviews "
                    "where application_id = %s and stage = %s "
                    "order by created_at limit 1",
                    (as_uuid(application_id), stage),
                )
                row = cur.fetchone()
        if row is None:
            return None
        return self.get(str(row[0]))

    def list_by_application(self, application_id: str) -> list[Interview]:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select id from interviews where application_id = %s "
                    "order by created_at",
                    (as_uuid(application_id),),
                )
                ids = [str(r[0]) for r in cur.fetchall()]
        interviews = [self.get(i) for i in ids]
        return [iv for iv in interviews if iv is not None]


class PgEvaluationRepository:
    def save_for_interview(
        self, interview_id: str, evaluations: list[AgentEvaluation]
    ) -> list[AgentEvaluation]:
        interview_uuid = as_uuid(interview_id)
        with get_connection() as conn:
            with conn.cursor() as cur:
                # Replace this interview's evaluations (cascade drops rubrics).
                cur.execute(
                    "delete from agent_evaluations where interview_id = %s",
                    (interview_uuid,),
                )
                for ev in evaluations:
                    cur.execute(
                        "insert into agent_evaluations "
                        "(interview_id, stage, agent_name, crew_name, "
                        "overall_score, reasoning, confidence, reason_codes, "
                        "partial) "
                        "values (%s, %s, %s, %s, %s, %s, %s, %s, %s) "
                        "returning id",
                        (
                            interview_uuid,
                            ev.stage,
                            ev.agent_name,
                            ev.crew_name,
                            ev.overall_score,
                            ev.reasoning,
                            ev.confidence,
                            Json(ev.reason_codes),
                            ev.partial,
                        ),
                    )
                    eval_id = cur.fetchone()[0]
                    for rs in ev.rubric_scores:
                        cur.execute(
                            "insert into rubric_scores "
                            "(agent_evaluation_id, blueprint_question_id, "
                            "criterion_name, score, reasoning, "
                            "positive_indicators, negative_indicators, quotes) "
                            "values (%s, %s, %s, %s, %s, %s, %s, %s)",
                            (
                                eval_id,
                                rs.blueprint_question_id,
                                rs.criterion_name,
                                rs.score,
                                rs.reasoning,
                                Json(rs.positive_indicators),
                                Json(rs.negative_indicators),
                                Json(rs.quotes),
                            ),
                        )
        return evaluations

    def list_by_interview(self, interview_id: str) -> list[AgentEvaluation]:
        interview_uuid = as_uuid(interview_id)
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select id, agent_name, crew_name, stage, overall_score, "
                    "reasoning, confidence, partial, reason_codes "
                    "from agent_evaluations where interview_id = %s "
                    "order by created_at",
                    (interview_uuid,),
                )
                eval_rows = cur.fetchall()
                result: list[AgentEvaluation] = []
                for er in eval_rows:
                    cur.execute(
                        "select blueprint_question_id, criterion_name, score, "
                        "reasoning, positive_indicators, negative_indicators, "
                        "quotes from rubric_scores where agent_evaluation_id = %s",
                        (er[0],),
                    )
                    rs_rows = cur.fetchall()
                    rubric_scores = [
                        RubricScore(
                            blueprint_question_id=rr[0],
                            criterion_name=rr[1],
                            score=to_float(rr[2]),
                            reasoning=rr[3] or "",
                            positive_indicators=rr[4] or [],
                            negative_indicators=rr[5] or [],
                            quotes=rr[6] or [],
                        )
                        for rr in rs_rows
                    ]
                    result.append(
                        AgentEvaluation(
                            agent_name=er[1],
                            crew_name=er[2],
                            stage=er[3],
                            overall_score=to_float(er[4]),
                            reasoning=er[5] or "",
                            confidence=to_float(er[6]),
                            partial=er[7],
                            rubric_scores=rubric_scores,
                            reason_codes=er[8] or [],
                        )
                    )
        return result
