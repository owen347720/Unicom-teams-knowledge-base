from pathlib import Path

import pytest

from modular_rag.adapters.persistence.database import Database
from modular_rag.adapters.persistence.evaluation_repository import SqliteEvaluationRepository
from modular_rag.application.evaluation.service import EvaluationService
from modular_rag.domain.evaluations import (
    EvaluationDataset,
    EvaluationReport,
    MetricResult,
)


class SequenceEvaluator:
    def __init__(self) -> None:
        self.calls = 0

    async def evaluate(self, dataset: EvaluationDataset) -> EvaluationReport:
        self.calls += 1
        value = 0.7 if self.calls == 1 else 0.85
        return EvaluationReport(
            run_id=f"eval-{self.calls}",
            dataset_fingerprint="d" * 64,
            settings_fingerprint="s" * 64,
            metrics=(
                MetricResult("mrr", value),
                MetricResult("hit_rate@5", 0.95),
            ),
        )


@pytest.mark.asyncio
async def test_evaluation_service_persists_compares_and_checks_thresholds(
    tmp_path: Path,
) -> None:
    database_path = tmp_path / "rag.sqlite3"
    database = Database(database_path)
    await database.create_schema()
    repository = SqliteEvaluationRepository(database.session_factory)
    service = EvaluationService(
        evaluator=SequenceEvaluator(),
        repository=repository,
        thresholds={"mrr": 0.8, "hit_rate@5": 0.9},
    )
    dataset_path = tmp_path / "golden.jsonl"
    dataset_path.write_text(
        '{"question":"q","relevant_chunk_ids":["c1"]}\n', encoding="utf-8"
    )

    baseline = await service.run_path(dataset_path)
    current = await service.run_path(dataset_path)
    comparison = await service.compare_runs(baseline.run_id, current.run_id)
    baseline_gate = service.check_thresholds(baseline)
    current_gate = service.check_thresholds(current)
    await database.dispose()

    reopened = Database(database_path)
    stored = await SqliteEvaluationRepository(reopened.session_factory).list_reports(limit=10)
    await reopened.dispose()

    assert [report.run_id for report in stored] == [current.run_id, baseline.run_id]
    assert comparison.metrics[0].name == "hit_rate@5"
    assert comparison.metrics[1].name == "mrr"
    assert comparison.metrics[1].delta == pytest.approx(0.15)
    assert comparison.metrics[1].status == "improved"
    assert not baseline_gate.passed
    assert baseline_gate.failures == ("mrr: 0.7000 < 0.8000",)
    assert current_gate.passed


@pytest.mark.asyncio
async def test_comparison_rejects_incompatible_dataset_or_settings(tmp_path: Path) -> None:
    database = Database(tmp_path / "rag.sqlite3")
    await database.create_schema()
    repository = SqliteEvaluationRepository(database.session_factory)
    first = EvaluationReport("one", "a" * 64, "s" * 64, (MetricResult("mrr", 0.5),))
    second = EvaluationReport("two", "b" * 64, "s" * 64, (MetricResult("mrr", 0.6),))
    await repository.save(first)
    await repository.save(second)
    service = EvaluationService(
        evaluator=SequenceEvaluator(), repository=repository, thresholds={}
    )

    with pytest.raises(ValueError, match="same dataset and settings"):
        await service.compare_runs("one", "two")
    await database.dispose()
