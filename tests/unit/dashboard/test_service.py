from datetime import UTC, datetime
from pathlib import Path

from modular_rag.application.evaluation.service import QualityGate
from modular_rag.application.ingestion.commands import IngestionResult
from modular_rag.domain.chunks import Chunk
from modular_rag.domain.documents import Document, DocumentVersion, IngestionStatus
from modular_rag.domain.evaluations import EvaluationReport, MetricResult
from modular_rag.interfaces.dashboard.services import DashboardService


class Documents:
    async def list_documents(self, *, limit: int, offset: int) -> list[Document]:
        del limit, offset
        return [Document("d1", "Guide", "file:///guide.pdf", datetime.now(UTC))]


class States:
    async def list_active_chunks(self) -> list[Chunk]:
        return [Chunk("c1", "v1", "Alpha content", "Alpha content", 0)]


class Ingestion:
    rebuilt = False

    async def ingest(self, command):  # type: ignore[no-untyped-def]
        now = datetime.now(UTC)
        document = Document("d1", command.title or "Guide", command.source.as_uri(), now)
        version = DocumentVersion("v1", "d1", "f" * 64, "v1", IngestionStatus.COMPLETED, now)
        return IngestionResult(document, version, ())

    async def rebuild_indexes(self) -> None:
        self.rebuilt = True


class Evaluations:
    async def list_reports(self, *, limit: int = 50) -> list[EvaluationReport]:
        del limit
        return [
            EvaluationReport(
                "e1", "d" * 64, "s" * 64, (MetricResult("mrr", 0.8),)
            )
        ]

    def check_thresholds(self, report: EvaluationReport) -> QualityGate:
        del report
        return QualityGate(True, ())

    async def evaluate_path(self, dataset_path: Path) -> dict[str, object]:
        return {"dataset": dataset_path.name, "gate_passed": True}


def test_dashboard_service_adapts_application_data_and_jsonl_traces(tmp_path: Path) -> None:
    trace_path = tmp_path / "traces.jsonl"
    trace_path.write_text(
        '{"trace_id":"tr_1","stage":"retrieval","duration_ms":12}\n',
        encoding="utf-8",
    )
    ingestion = Ingestion()
    service = DashboardService(
        documents=Documents(),  # type: ignore[arg-type]
        states=States(),  # type: ignore[arg-type]
        ingestion=ingestion,  # type: ignore[arg-type]
        evaluations=Evaluations(),  # type: ignore[arg-type]
        trace_path=trace_path,
    )

    assert service.overview().document_count == 1
    assert service.overview().chunk_count == 1
    assert service.documents()[0]["title"] == "Guide"
    assert service.chunks("alpha")[0]["id"] == "c1"
    assert service.traces("tr_1", "retrieval")[0]["duration_ms"] == 12
    assert service.evaluation_runs()[0]["gate_passed"] is True
    assert service.run_evaluation("baseline.jsonl")["dataset"] == "baseline.jsonl"
    service.rebuild_indexes()
    assert ingestion.rebuilt
