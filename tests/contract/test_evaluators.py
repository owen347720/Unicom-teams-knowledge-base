from collections.abc import Mapping, Sequence

import pytest

from modular_rag.adapters.evaluators.ragas_evaluator import (
    RagasBackendResult,
    RagasEvaluator,
    to_ragas_dataset,
)
from modular_rag.application.query.pipeline import SearchResult
from modular_rag.domain.chunks import Chunk, ScoredChunk
from modular_rag.domain.errors import DomainError
from modular_rag.domain.evaluations import EvaluationDataset, EvaluationSample
from modular_rag.domain.queries import QueryRequest, QueryResult

DATASET = EvaluationDataset(
    name="generation",
    samples=(
        EvaluationSample(
            question="What is RAG?",
            relevant_chunk_ids=frozenset({"c1"}),
            reference_answer="Retrieval-augmented generation.",
        ),
    ),
)


def test_to_ragas_dataset_uses_current_single_turn_field_names() -> None:
    rows = to_ragas_dataset(
        DATASET,
        answers=["RAG combines retrieval and generation."],
        contexts=[["RAG retrieves evidence before generation."]],
    )

    assert rows == [
        {
            "user_input": "What is RAG?",
            "response": "RAG combines retrieval and generation.",
            "retrieved_contexts": ["RAG retrieves evidence before generation."],
            "reference": "Retrieval-augmented generation.",
        }
    ]


class FakeQuery:
    async def query(self, request: QueryRequest) -> QueryResult:
        return QueryResult("grounded answer [S1]", (), "tr_eval")

    async def search_only(self, question: str, top_k: int = 8) -> SearchResult:
        del question, top_k
        chunk = Chunk("c1", "v1", "context", "context", 0)
        return SearchResult((ScoredChunk(chunk, 0.9),), degraded=False)


class FakeRagasBackend:
    def __init__(self) -> None:
        self.rows: Sequence[Mapping[str, object]] = ()
        self.metrics: tuple[str, ...] = ()

    async def evaluate(
        self,
        rows: Sequence[Mapping[str, object]],
        metrics: tuple[str, ...],
    ) -> RagasBackendResult:
        self.rows = rows
        self.metrics = metrics
        return RagasBackendResult(
            metrics={"faithfulness": 0.8, "answer_relevancy": 0.7},
            prompt_tokens=120,
            completion_tokens=30,
            estimated_cost=0.012,
        )


@pytest.mark.asyncio
async def test_ragas_evaluator_maps_backend_metrics_and_usage_to_common_report() -> None:
    backend = FakeRagasBackend()
    evaluator = RagasEvaluator(
        query=FakeQuery(),
        backend=backend,
        metrics=("faithfulness", "answer_relevancy"),
        top_k=4,
        settings_fingerprint="a" * 64,
    )

    report = await evaluator.evaluate(DATASET)

    assert {item.name: item.value for item in report.metrics} == {
        "answer_relevancy": 0.7,
        "faithfulness": 0.8,
    }
    assert report.metadata == {
        "sample_count": 1,
        "prompt_tokens": 120,
        "completion_tokens": 30,
        "estimated_cost": 0.012,
    }
    assert backend.metrics == ("faithfulness", "answer_relevancy")
    assert backend.rows[0]["retrieved_contexts"] == ["context"]


@pytest.mark.asyncio
async def test_ragas_evaluator_reports_missing_optional_extra(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import modular_rag.adapters.evaluators.ragas_evaluator as module

    def missing(name: str):  # type: ignore[no-untyped-def]
        del name
        raise ModuleNotFoundError("ragas")

    monkeypatch.setattr(module, "import_module", missing)
    evaluator = RagasEvaluator(
        query=FakeQuery(),
        metrics=("faithfulness",),
        top_k=2,
        settings_fingerprint="b" * 64,
    )

    with pytest.raises(DomainError, match="evaluation extra") as exc_info:
        await evaluator.evaluate(DATASET)
    assert exc_info.value.code == "RAGAS_NOT_INSTALLED"
