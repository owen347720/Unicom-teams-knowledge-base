"""Model-free retrieval quality evaluator."""

from typing import Protocol

from modular_rag.application.evaluation.datasets import dataset_fingerprint
from modular_rag.application.evaluation.metrics import (
    hit_rate_at_k,
    mrr,
    ndcg_at_k,
    recall_at_k,
)
from modular_rag.application.query.pipeline import SearchResult
from modular_rag.domain.evaluations import EvaluationDataset, EvaluationReport, MetricResult
from modular_rag.domain.ids import new_id


class SearchUseCase(Protocol):
    async def search_only(self, question: str, top_k: int = 8) -> SearchResult: ...


class CustomEvaluator:
    def __init__(
        self,
        *,
        search: SearchUseCase,
        top_k: int,
        settings_fingerprint: str,
    ) -> None:
        if top_k < 1:
            raise ValueError("top_k must be at least 1")
        self._search = search
        self._top_k = top_k
        self._settings_fingerprint = settings_fingerprint

    async def evaluate(self, dataset: EvaluationDataset) -> EvaluationReport:
        if not dataset.samples:
            raise ValueError("evaluation dataset must not be empty")
        rankings: list[list[str]] = []
        relevant: list[frozenset[str]] = []
        for sample in dataset.samples:
            result = await self._search.search_only(sample.question, self._top_k)
            rankings.append([item.chunk.id for item in result.chunks])
            relevant.append(sample.relevant_chunk_ids)
        metrics = (
            MetricResult(
                name=f"hit_rate@{self._top_k}",
                value=hit_rate_at_k(rankings, relevant, k=self._top_k),
            ),
            MetricResult(
                name=f"recall@{self._top_k}",
                value=recall_at_k(rankings, relevant, k=self._top_k),
            ),
            MetricResult(name="mrr", value=mrr(rankings, relevant)),
            MetricResult(
                name=f"ndcg@{self._top_k}",
                value=ndcg_at_k(rankings, relevant, k=self._top_k),
            ),
        )
        return EvaluationReport(
            run_id=new_id("eval"),
            dataset_fingerprint=dataset_fingerprint(dataset),
            settings_fingerprint=self._settings_fingerprint,
            metrics=metrics,
        )
