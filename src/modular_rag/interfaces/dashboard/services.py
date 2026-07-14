"""Synchronous Streamlit view adapter over asynchronous application services."""

import asyncio
import json
from collections.abc import Coroutine
from pathlib import Path
from typing import Any, Protocol, cast

from modular_rag.application.evaluation.service import QualityGate
from modular_rag.application.ingestion.commands import IngestCommand, IngestionResult
from modular_rag.domain.evaluations import EvaluationReport
from modular_rag.interfaces.dashboard.data import OverviewSnapshot
from modular_rag.ports.repositories import DocumentRepository, IngestionRepository


class IngestionUseCases(Protocol):
    async def ingest(self, command: IngestCommand) -> IngestionResult: ...

    async def rebuild_indexes(self) -> None: ...


class EvaluationUseCases(Protocol):
    async def list_reports(self, *, limit: int = 50) -> list[EvaluationReport]: ...

    def check_thresholds(self, report: EvaluationReport) -> QualityGate: ...

    async def evaluate_path(self, dataset_path: Path) -> dict[str, object]: ...


def _run[T](coroutine: Coroutine[Any, Any, T]) -> T:
    return asyncio.run(coroutine)


class DashboardService:
    def __init__(
        self,
        *,
        documents: DocumentRepository,
        states: IngestionRepository,
        ingestion: IngestionUseCases,
        evaluations: EvaluationUseCases,
        trace_path: Path,
    ) -> None:
        self._documents = documents
        self._states = states
        self._ingestion = ingestion
        self._evaluations = evaluations
        self._trace_path = trace_path

    def overview(self) -> OverviewSnapshot:
        documents = _run(self._documents.list_documents(limit=100_000, offset=0))
        chunks = _run(self._states.list_active_chunks())
        return OverviewSnapshot(document_count=len(documents), chunk_count=len(chunks))

    def documents(self) -> list[dict[str, object]]:
        documents = _run(self._documents.list_documents(limit=1000, offset=0))
        return [
            {
                "id": item.id,
                "title": item.title,
                "source_uri": item.source_uri,
                "created_at": item.created_at.isoformat(),
            }
            for item in documents
        ]

    def chunks(self, query: str) -> list[dict[str, object]]:
        chunks = _run(self._states.list_active_chunks())
        needle = query.casefold().strip()
        return [
            {
                "id": item.id,
                "document_version_id": item.document_version_id,
                "text": item.text,
                "ordinal": item.ordinal,
                **dict(item.metadata),
            }
            for item in chunks
            if not needle
            or needle in item.id.casefold()
            or needle in item.retrieval_text.casefold()
        ]

    def ingestion_jobs(self) -> list[dict[str, object]]:
        return []

    def traces(self, trace_id: str, stage: str) -> list[dict[str, object]]:
        if not self._trace_path.exists():
            return []
        rows: list[dict[str, object]] = []
        for line in self._trace_path.read_text(encoding="utf-8").splitlines():
            try:
                row = cast(dict[str, object], json.loads(line))
            except (TypeError, json.JSONDecodeError):
                continue
            if trace_id and row.get("trace_id") != trace_id:
                continue
            if stage and row.get("stage") != stage:
                continue
            rows.append(row)
        return rows

    def evaluation_runs(self) -> list[dict[str, object]]:
        reports = _run(self._evaluations.list_reports(limit=50))
        return [
            {
                "run_id": report.run_id,
                "dataset_fingerprint": report.dataset_fingerprint[:12],
                "settings_fingerprint": report.settings_fingerprint[:12],
                "gate_passed": self._evaluations.check_thresholds(report).passed,
                **{metric.name: metric.value for metric in report.metrics},
            }
            for report in reports
        ]

    def ingest(self, path: str, title: str | None) -> dict[str, object]:
        result = _run(
            self._ingestion.ingest(IngestCommand(source=Path(path).resolve(), title=title))
        )
        return {
            "document_id": result.document.id,
            "version_id": result.version.id,
            "status": result.version.status.value,
            "chunk_count": len(result.chunks),
            "idempotent": result.idempotent,
        }

    def rebuild_indexes(self) -> None:
        _run(self._ingestion.rebuild_indexes())

    def run_evaluation(self, dataset_path: str) -> dict[str, object]:
        return _run(self._evaluations.evaluate_path(Path(dataset_path)))
