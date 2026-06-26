"""In-memory repository for screening reports (SPEC 7.2, 11).

This phase is in-memory only; the Supabase/Postgres ``screening_reports``
implementation is a later phase. A report holds the two per-agent
``AgentScreening`` evaluations plus the aggregated decision. Reports are stored
and returned as deep copies so callers can never alter persisted state.

An application maps to a single screening report this phase; saving again for
the same application replaces the previous one.
"""
import copy

from app.domain.screening import ScreeningReport


class InMemoryScreeningRepository:
    def __init__(self) -> None:
        # application_id -> ScreeningReport (carries hr + senior evaluations).
        self._reports: dict[str, ScreeningReport] = {}

    def save_report(self, report: ScreeningReport) -> ScreeningReport:
        stored = copy.deepcopy(report)
        self._reports[stored.application_id] = stored
        return copy.deepcopy(stored)

    def get_report_by_application(self, application_id: str) -> ScreeningReport | None:
        report = self._reports.get(application_id)
        return copy.deepcopy(report) if report is not None else None
