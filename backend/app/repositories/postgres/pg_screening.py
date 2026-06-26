"""Postgres-backed screening-report repository (SPEC 7.2, 9, 11).

Mirrors the in-memory ``InMemoryScreeningRepository`` in
``app/repositories/screening_repository.py``: same ``save_report`` /
``get_report_by_application`` methods, returning the same frozen
``ScreeningReport`` (carrying the two per-agent ``AgentScreening`` objects).

Storage layout: the aggregate is written to a flat ``screening_reports`` row
(hr_score, senior_score, total_score, recommendation, confidence, partial, and
the union of the two agents' lists for queryability). Each agent's full data is
written to its own ``agent_evaluations`` row (stage='screening',
crew_name='screening', interview_id NULL) so the report can be reconstructed
faithfully. There is one report per application: saving again replaces the prior
``screening_reports`` row and the two screening ``agent_evaluations`` rows.
"""
from psycopg.types.json import Json

from app.db.connection import get_connection
from app.domain.screening import AgentScreening, ScreeningReport
from app.repositories.postgres.base import as_uuid, to_float, to_iso


def _union(*lists) -> list:
    """Order-preserving de-duplicated concatenation of the given lists."""
    out: list = []
    for lst in lists:
        for item in lst or []:
            if item not in out:
                out.append(item)
    return out


def _to_agent(row) -> AgentScreening:
    # row: agent_name, score, recommendation, confidence, reasoning,
    #      positive_indicators, negative_indicators, reason_codes, quotes
    return AgentScreening(
        agent=row[0],
        score=to_float(row[1]),
        strengths=row[5] or [],
        weaknesses=row[6] or [],
        gaps=[],
        missing_must=[],
        risks=[],
        reason_codes=row[7] or [],
        recommendation=row[2],
        explanation=row[4] or "",
        confidence=to_float(row[3]),
        quotes=row[8] or [],
    )


def _empty_agent(name: str) -> AgentScreening:
    return AgentScreening(
        agent=name,
        score=0.0,
        strengths=[],
        weaknesses=[],
        gaps=[],
        missing_must=[],
        risks=[],
        reason_codes=[],
        recommendation="",
        explanation="",
        confidence=0.0,
        quotes=[],
    )


class PgScreeningRepository:
    def save_report(self, report: ScreeningReport) -> ScreeningReport:
        app_uuid = as_uuid(report.application_id)
        hr, senior = report.hr, report.senior
        with get_connection() as conn:
            with conn.cursor() as cur:
                # One report per application: drop any previous screening rows.
                cur.execute(
                    "delete from agent_evaluations "
                    "where application_id = %s and stage = 'screening'",
                    (app_uuid,),
                )
                cur.execute(
                    "delete from screening_reports where application_id = %s",
                    (app_uuid,),
                )
                cur.execute(
                    "insert into screening_reports "
                    "(application_id, hr_score, senior_score, total_score, "
                    "recommendation, confidence, partial, strengths, weaknesses, "
                    "gaps, missing_must, risks, reason_codes, quotes) "
                    "values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (
                        app_uuid,
                        hr.score,
                        senior.score,
                        report.total_score,
                        report.recommendation,
                        report.confidence,
                        report.partial,
                        Json(_union(hr.strengths, senior.strengths)),
                        Json(_union(hr.weaknesses, senior.weaknesses)),
                        Json(_union(hr.gaps, senior.gaps)),
                        Json(_union(hr.missing_must, senior.missing_must)),
                        Json(_union(hr.risks, senior.risks)),
                        Json(_union(hr.reason_codes, senior.reason_codes)),
                        Json(_union(hr.quotes, senior.quotes)),
                    ),
                )
                for agent in (hr, senior):
                    cur.execute(
                        "insert into agent_evaluations "
                        "(application_id, interview_id, stage, agent_name, "
                        "crew_name, score, recommendation, confidence, reasoning, "
                        "positive_indicators, negative_indicators, reason_codes, "
                        "quotes, partial) "
                        "values (%s, null, 'screening', %s, 'screening', %s, %s, "
                        "%s, %s, %s, %s, %s, %s, %s)",
                        (
                            app_uuid,
                            agent.agent,
                            agent.score,
                            agent.recommendation,
                            agent.confidence,
                            agent.explanation,
                            Json(agent.strengths),
                            Json(agent.weaknesses),
                            Json(agent.reason_codes),
                            Json(agent.quotes),
                            False,
                        ),
                    )
        return report

    def get_report_by_application(
        self, application_id: str
    ) -> ScreeningReport | None:
        app_uuid = as_uuid(application_id)
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "select total_score, recommendation, confidence, partial, "
                    "created_at from screening_reports where application_id = %s",
                    (app_uuid,),
                )
                report_row = cur.fetchone()
                if report_row is None:
                    return None
                cur.execute(
                    "select agent_name, score, recommendation, confidence, "
                    "reasoning, positive_indicators, negative_indicators, "
                    "reason_codes, quotes from agent_evaluations "
                    "where application_id = %s and stage = 'screening'",
                    (app_uuid,),
                )
                agent_rows = cur.fetchall()
        agents = {r[0]: _to_agent(r) for r in agent_rows}
        return ScreeningReport(
            application_id=application_id,
            hr=agents.get("hr") or _empty_agent("hr"),
            senior=agents.get("senior") or _empty_agent("senior"),
            total_score=to_float(report_row[0]),
            recommendation=report_row[1],
            confidence=to_float(report_row[2]),
            partial=report_row[3],
            created_at=to_iso(report_row[4]),
        )
