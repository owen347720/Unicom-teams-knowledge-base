"""SQLite persistence for replayable evaluation reports."""

import json
from datetime import UTC, datetime
from typing import Any, cast

from sqlalchemy import select

from modular_rag.adapters.persistence.database import SessionFactory
from modular_rag.adapters.persistence.models import EvaluationRunRecord
from modular_rag.domain.evaluations import EvaluationReport, MetricResult


class SqliteEvaluationRepository:
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    async def save(self, report: EvaluationReport) -> None:
        payload = {
            "metrics": [
                {"name": metric.name, "value": metric.value} for metric in report.metrics
            ],
            "metadata": dict(report.metadata),
        }
        async with self._session_factory() as session, session.begin():
            await session.merge(
                EvaluationRunRecord(
                    id=report.run_id,
                    dataset_fingerprint=report.dataset_fingerprint,
                    settings_fingerprint=report.settings_fingerprint,
                    report_json=json.dumps(payload, ensure_ascii=False, sort_keys=True),
                    created_at=datetime.now(UTC).isoformat(),
                )
            )

    async def get(self, run_id: str) -> EvaluationReport | None:
        async with self._session_factory() as session:
            record = await session.get(EvaluationRunRecord, run_id)
            return self._to_domain(record) if record else None

    async def list_reports(self, *, limit: int) -> list[EvaluationReport]:
        async with self._session_factory() as session:
            records = (
                await session.scalars(
                    select(EvaluationRunRecord)
                    .order_by(EvaluationRunRecord.created_at.desc())
                    .limit(limit)
                )
            ).all()
            return [self._to_domain(record) for record in records]

    @staticmethod
    def _to_domain(record: EvaluationRunRecord) -> EvaluationReport:
        payload = cast(dict[str, Any], json.loads(record.report_json))
        rows = cast(list[dict[str, Any]], payload.get("metrics", []))
        return EvaluationReport(
            run_id=record.id,
            dataset_fingerprint=record.dataset_fingerprint,
            settings_fingerprint=record.settings_fingerprint,
            metrics=tuple(
                MetricResult(name=str(row["name"]), value=float(row["value"]))
                for row in rows
            ),
            metadata=cast(dict[str, object], payload.get("metadata", {})),
        )
