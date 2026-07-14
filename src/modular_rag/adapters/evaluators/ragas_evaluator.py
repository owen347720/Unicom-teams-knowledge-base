"""Optional Ragas adapter isolated behind the common Evaluator port."""

import asyncio
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from importlib import import_module
from typing import Any, Protocol, cast

from modular_rag.application.evaluation.datasets import dataset_fingerprint
from modular_rag.application.query.pipeline import SearchResult
from modular_rag.domain.errors import DomainError
from modular_rag.domain.evaluations import EvaluationDataset, EvaluationReport, MetricResult
from modular_rag.domain.ids import new_id
from modular_rag.domain.queries import QueryRequest, QueryResult


@dataclass(frozen=True, slots=True)
class RagasBackendResult:
    metrics: Mapping[str, float]
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    estimated_cost: float | None = None


class RagasBackend(Protocol):
    async def evaluate(
        self,
        rows: Sequence[Mapping[str, object]],
        metrics: tuple[str, ...],
    ) -> RagasBackendResult: ...


class QueryUseCases(Protocol):
    async def query(self, request: QueryRequest) -> QueryResult: ...

    async def search_only(self, question: str, top_k: int = 8) -> SearchResult: ...


def to_ragas_dataset(
    dataset: EvaluationDataset,
    *,
    answers: Sequence[str],
    contexts: Sequence[Sequence[str]],
) -> list[dict[str, object]]:
    if len(dataset.samples) != len(answers) or len(dataset.samples) != len(contexts):
        raise ValueError("dataset, answers, and contexts must have the same length")
    return [
        {
            "user_input": sample.question,
            "response": answer,
            "retrieved_contexts": list(sample_contexts),
            "reference": sample.reference_answer,
        }
        for sample, answer, sample_contexts in zip(
            dataset.samples, answers, contexts, strict=True
        )
    ]


class RagasEvaluator:
    def __init__(
        self,
        *,
        query: QueryUseCases,
        metrics: tuple[str, ...],
        top_k: int,
        settings_fingerprint: str,
        backend: RagasBackend | None = None,
    ) -> None:
        if top_k < 1:
            raise ValueError("top_k must be at least 1")
        if not metrics:
            raise ValueError("at least one Ragas metric is required")
        self._query = query
        self._metrics = metrics
        self._top_k = top_k
        self._settings_fingerprint = settings_fingerprint
        self._backend = backend

    async def evaluate(self, dataset: EvaluationDataset) -> EvaluationReport:
        backend = self._backend or _load_ragas_backend()
        answers: list[str] = []
        contexts: list[list[str]] = []
        for sample in dataset.samples:
            answer, search = await asyncio.gather(
                self._query.query(QueryRequest(question=sample.question, top_k=self._top_k)),
                self._query.search_only(sample.question, self._top_k),
            )
            answers.append(answer.answer)
            contexts.append([item.chunk.text for item in search.chunks])
        rows = to_ragas_dataset(dataset, answers=answers, contexts=contexts)
        try:
            result = await backend.evaluate(rows, self._metrics)
        except DomainError:
            raise
        except Exception as error:
            raise DomainError(
                code="RAGAS_EVALUATION_FAILED",
                safe_message="Ragas evaluation failed",
            ) from error
        return EvaluationReport(
            run_id=new_id("eval"),
            dataset_fingerprint=dataset_fingerprint(dataset),
            settings_fingerprint=self._settings_fingerprint,
            metrics=tuple(
                MetricResult(name=name, value=float(value))
                for name, value in sorted(result.metrics.items())
            ),
            metadata={
                "sample_count": len(dataset.samples),
                "prompt_tokens": result.prompt_tokens,
                "completion_tokens": result.completion_tokens,
                "estimated_cost": result.estimated_cost,
            },
        )


class _OfficialRagasBackend:
    def __init__(self, ragas: Any, schema: Any, metrics_module: Any) -> None:
        self._ragas = ragas
        self._schema = schema
        self._metrics_module = metrics_module

    async def evaluate(
        self,
        rows: Sequence[Mapping[str, object]],
        metrics: tuple[str, ...],
    ) -> RagasBackendResult:
        return await asyncio.to_thread(self._evaluate_sync, rows, metrics)

    def _evaluate_sync(
        self,
        rows: Sequence[Mapping[str, object]],
        metrics: tuple[str, ...],
    ) -> RagasBackendResult:
        dataset = self._schema.EvaluationDataset.from_list([dict(row) for row in rows])
        metric_objects = [_create_metric(self._metrics_module, name) for name in metrics]
        result = self._ragas.evaluate(dataset=dataset, metrics=metric_objects)
        frame = result.to_pandas()
        values = {name: float(frame[name].mean()) for name in metrics}
        return RagasBackendResult(metrics=values)


def _load_ragas_backend() -> RagasBackend:
    try:
        return _OfficialRagasBackend(
            import_module("ragas"),
            import_module("ragas.dataset_schema"),
            import_module("ragas.metrics"),
        )
    except ModuleNotFoundError as error:
        raise DomainError(
            code="RAGAS_NOT_INSTALLED",
            safe_message="install the evaluation extra to use Ragas",
        ) from error


def _create_metric(module: Any, name: str) -> object:
    class_names = {
        "faithfulness": "Faithfulness",
        "answer_relevancy": "AnswerRelevancy",
        "context_precision": "ContextPrecision",
        "context_recall": "ContextRecall",
    }
    try:
        metric_type = cast(type[object], getattr(module, class_names[name]))
    except (AttributeError, KeyError) as error:
        raise DomainError(
            code="RAGAS_METRIC_UNSUPPORTED",
            safe_message=f"unsupported Ragas metric: {name}",
        ) from error
    return metric_type()
