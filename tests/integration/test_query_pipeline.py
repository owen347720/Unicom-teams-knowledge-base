import asyncio
from collections.abc import Sequence

import pytest

from fakes.models import FakeEmbeddingProvider, FakeLLMProvider
from fakes.processing import FakeTraceWriter
from fakes.retrieval import FakeReranker, FakeSparseRetriever
from modular_rag.application.observability.service import TraceService
from modular_rag.application.query.budgeting import ContextBudgeter
from modular_rag.application.query.fusion import RRFFusion
from modular_rag.application.query.pipeline import QueryPipeline
from modular_rag.application.query.service import QueryService
from modular_rag.domain.chunks import Chunk, ScoredChunk
from modular_rag.domain.errors import DomainError
from modular_rag.domain.models import GenerationRequest, GenerationResult
from modular_rag.domain.queries import QueryRequest


def _result(chunk_id: str, text: str, score: float = 0.5) -> ScoredChunk:
    return ScoredChunk(
        chunk=Chunk(
            id=chunk_id,
            document_version_id="ver-1",
            text=text,
            retrieval_text=text,
            ordinal=0,
            metadata={"document_id": "doc-1", "title": "Manual", "page": 3},
        ),
        score=score,
    )


class StaticVectorStore:
    def __init__(self, results: Sequence[ScoredChunk] = ()) -> None:
        self.results = list(results)

    async def search(self, embedding: Sequence[float], top_k: int) -> list[ScoredChunk]:
        del embedding
        return self.results[:top_k]


class FailingSparseRetriever:
    async def search(self, query: str, top_k: int) -> list[ScoredChunk]:
        del query, top_k
        raise DomainError(code="SPARSE_DOWN", safe_message="sparse unavailable")


class FailingReranker:
    async def rerank(
        self, query: str, chunks: Sequence[ScoredChunk], top_k: int
    ) -> list[ScoredChunk]:
        del query, chunks, top_k
        raise DomainError(code="RERANK_DOWN", safe_message="reranker unavailable")


class SlowLLM:
    async def generate(self, request: GenerationRequest) -> GenerationResult:
        del request
        await asyncio.sleep(0.05)
        return GenerationResult(text="late", model="slow")


def _pipeline(
    *,
    sparse: object,
    dense: StaticVectorStore,
    llm: object,
    reranker: object | None = None,
    trace_writer: FakeTraceWriter | None = None,
    generation_timeout_seconds: float = 2.0,
) -> QueryPipeline:
    return QueryPipeline(
        embedding=FakeEmbeddingProvider(),
        sparse=sparse,  # type: ignore[arg-type]
        vector_store=dense,  # type: ignore[arg-type]
        fusion=RRFFusion(),
        reranker=reranker,  # type: ignore[arg-type]
        budgeter=ContextBudgeter(max_tokens=200),
        llm=llm,  # type: ignore[arg-type]
        trace=TraceService(trace_writer) if trace_writer else None,
        generation_timeout_seconds=generation_timeout_seconds,
    )


@pytest.mark.asyncio
async def test_query_pipeline_returns_answer_evidence_citations_and_trace() -> None:
    first = _result("a", "Alpha evidence")
    second = _result("b", "Beta evidence")
    trace_writer = FakeTraceWriter()
    pipeline = _pipeline(
        sparse=FakeSparseRetriever(results=[first]),
        dense=StaticVectorStore([second, first]),
        llm=FakeLLMProvider(responses=["Grounded answer [S1]."]),
        reranker=FakeReranker(),
        trace_writer=trace_writer,
    )

    result = await QueryService(pipeline).query(QueryRequest(question="What?", top_k=2))

    assert result.answer == "Grounded answer [S1]."
    assert len(result.evidence) == 2
    assert result.trace_id.startswith("tr_")
    assert not result.degraded
    assert trace_writer.events[-1].stage == "query.complete"


@pytest.mark.asyncio
async def test_query_pipeline_returns_explicit_empty_result_without_generation() -> None:
    llm = FakeLLMProvider(responses=["must not be used"])
    pipeline = _pipeline(
        sparse=FakeSparseRetriever(), dense=StaticVectorStore(), llm=llm
    )

    result = await pipeline.query(QueryRequest(question="missing"))

    assert result.answer == "知识库中未找到相关证据。"
    assert result.evidence == ()


@pytest.mark.asyncio
async def test_query_pipeline_marks_single_route_and_reranker_fallback_as_degraded() -> None:
    candidate = _result("a", "Available evidence")
    pipeline = _pipeline(
        sparse=FailingSparseRetriever(),
        dense=StaticVectorStore([candidate]),
        llm=FakeLLMProvider(responses=["answer [S1]"]),
        reranker=FailingReranker(),
    )

    result = await pipeline.query(QueryRequest(question="question"))

    assert result.degraded
    assert [item.chunk_id for item in result.evidence] == ["a"]


@pytest.mark.asyncio
async def test_query_pipeline_maps_generation_timeout_to_stable_error() -> None:
    pipeline = _pipeline(
        sparse=FakeSparseRetriever(results=[_result("a", "evidence")]),
        dense=StaticVectorStore(),
        llm=SlowLLM(),
        generation_timeout_seconds=0.001,
    )

    with pytest.raises(DomainError) as exc_info:
        await pipeline.query(QueryRequest(question="question"))

    assert exc_info.value.code == "GENERATION_TIMEOUT"
