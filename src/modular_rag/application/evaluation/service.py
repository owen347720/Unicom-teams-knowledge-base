"""Evaluation execution, persistence, comparison, and quality gates."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from modular_rag.application.evaluation.datasets import GoldenDataset
from modular_rag.domain.evaluations import EvaluationReport
from modular_rag.ports.evaluation import EvaluationRepository, Evaluator


@dataclass(frozen=True, slots=True)
class MetricComparison:
    name: str
    baseline: float
    current: float
    delta: float
    status: str


@dataclass(frozen=True, slots=True)
class EvaluationComparison:
    baseline_run_id: str
    current_run_id: str
    metrics: tuple[MetricComparison, ...]


@dataclass(frozen=True, slots=True)
class QualityGate:
    passed: bool
    failures: tuple[str, ...]


class EvaluationService:
    def __init__(
        self,
        *,
        evaluator: Evaluator,
        repository: EvaluationRepository,
        thresholds: Mapping[str, float],
    ) -> None:
        self._evaluator = evaluator
        self._repository = repository
        self._thresholds = dict(thresholds)

    async def run_path(self, dataset_path: Path) -> EvaluationReport:
        dataset = GoldenDataset.from_jsonl(dataset_path).to_domain()
        report = await self._evaluator.evaluate(dataset)
        await self._repository.save(report)
        return report

    async def evaluate_path(self, dataset_path: Path) -> dict[str, object]:
        report = await self.run_path(dataset_path)
        gate = self.check_thresholds(report)
        return {
            "run_id": report.run_id,
            "dataset_fingerprint": report.dataset_fingerprint,
            "settings_fingerprint": report.settings_fingerprint,
            "metrics": {metric.name: metric.value for metric in report.metrics},
            "gate_passed": gate.passed,
            "gate_failures": list(gate.failures),
            "metadata": dict(report.metadata),
        }

    async def compare_runs(self, baseline_run_id: str, current_run_id: str) -> EvaluationComparison:
        baseline = await self._repository.get(baseline_run_id)
        current = await self._repository.get(current_run_id)
        if baseline is None or current is None:
            raise ValueError("evaluation run not found")
        if (
            baseline.dataset_fingerprint != current.dataset_fingerprint
            or baseline.settings_fingerprint != current.settings_fingerprint
        ):
            raise ValueError("comparison requires the same dataset and settings")
        baseline_metrics = {item.name: item.value for item in baseline.metrics}
        current_metrics = {item.name: item.value for item in current.metrics}
        names = sorted(baseline_metrics.keys() & current_metrics.keys())
        comparisons = []
        for name in names:
            delta = current_metrics[name] - baseline_metrics[name]
            status = "improved" if delta > 0 else "regressed" if delta < 0 else "unchanged"
            comparisons.append(
                MetricComparison(
                    name=name,
                    baseline=baseline_metrics[name],
                    current=current_metrics[name],
                    delta=delta,
                    status=status,
                )
            )
        return EvaluationComparison(baseline_run_id, current_run_id, tuple(comparisons))

    def check_thresholds(self, report: EvaluationReport) -> QualityGate:
        values = {metric.name: metric.value for metric in report.metrics}
        failures = tuple(
            f"{name}: {values.get(name, 0.0):.4f} < {minimum:.4f}"
            for name, minimum in sorted(self._thresholds.items())
            if values.get(name, 0.0) < minimum
        )
        return QualityGate(passed=not failures, failures=failures)

    async def list_reports(self, *, limit: int = 50) -> list[EvaluationReport]:
        return await self._repository.list_reports(limit=limit)
