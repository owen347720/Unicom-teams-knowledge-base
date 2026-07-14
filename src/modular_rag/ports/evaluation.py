"""RAG evaluation ports."""

from typing import Protocol, runtime_checkable

from modular_rag.domain.evaluations import EvaluationDataset, EvaluationReport


@runtime_checkable
class Evaluator(Protocol):
    async def evaluate(self, dataset: EvaluationDataset) -> EvaluationReport: ...


@runtime_checkable
class EvaluationRepository(Protocol):
    async def save(self, report: EvaluationReport) -> None: ...

    async def get(self, run_id: str) -> EvaluationReport | None: ...

    async def list_reports(self, *, limit: int) -> list[EvaluationReport]: ...
