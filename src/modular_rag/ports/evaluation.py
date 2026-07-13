"""RAG evaluation port."""

from typing import Protocol, runtime_checkable

from modular_rag.domain.evaluations import EvaluationDataset, EvaluationReport


@runtime_checkable
class Evaluator(Protocol):
    async def evaluate(self, dataset: EvaluationDataset) -> EvaluationReport: ...
