"""Application pipeline for hybrid retrieval and grounded generation."""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from time import monotonic

from modular_rag.application.observability.service import TraceService
from modular_rag.application.query.budgeting import ContextBudgeter
from modular_rag.application.query.citations import CitationBuilder
from modular_rag.application.query.fusion import RRFFusion
from modular_rag.domain.chunks import ScoredChunk
from modular_rag.domain.errors import DomainError
from modular_rag.domain.ids import new_id
from modular_rag.domain.models import GenerationRequest
from modular_rag.domain.queries import QueryRequest, QueryResult
from modular_rag.domain.traces import TraceStatus
from modular_rag.ports.models import EmbeddingProvider, LLMProvider
from modular_rag.ports.reranking import Reranker
from modular_rag.ports.retrieval import SparseRetriever, VectorStore


@dataclass(frozen=True, slots=True)
class SearchResult:
    chunks: tuple[ScoredChunk, ...]
    degraded: bool


class QueryPipeline:
    def __init__(
        self,
        *,
        embedding: EmbeddingProvider,
        sparse: SparseRetriever,
        vector_store: VectorStore,
        fusion: RRFFusion,
        budgeter: ContextBudgeter,
        llm: LLMProvider,
        reranker: Reranker | None = None,
        trace: TraceService | None = None,
        generation_timeout_seconds: float = 30.0,
    ) -> None:
        if generation_timeout_seconds <= 0:
            raise ValueError("generation_timeout_seconds must be positive")
        self._embedding = embedding
        self._sparse = sparse
        self._vector_store = vector_store
        self._fusion = fusion
        self._budgeter = budgeter
        self._llm = llm
        self._reranker = reranker
        self._trace = trace
        self._generation_timeout_seconds = generation_timeout_seconds
        self._citations = CitationBuilder()

    async def _dense_search(self, question: str, top_k: int) -> list[ScoredChunk]:
        embedding = await self._embedding.embed_query(question)
        return await self._vector_store.search(embedding, top_k)

    @staticmethod
    def _with_route_ranks(route: str, chunks: Sequence[ScoredChunk]) -> list[ScoredChunk]:
        return [
            ScoredChunk(chunk=item.chunk, score=item.score, ranks={route: rank})
            for rank, item in enumerate(chunks, start=1)
        ]

    async def search_only(self, question: str, top_k: int) -> SearchResult:
        if top_k < 1:
            raise ValueError("top_k must be at least 1")
        sparse_result, dense_result = await asyncio.gather(
            self._sparse.search(question, top_k),
            self._dense_search(question, top_k),
            return_exceptions=True,
        )
        routes: list[list[ScoredChunk]] = []
        failures = 0
        if isinstance(sparse_result, BaseException):
            failures += 1
        else:
            routes.append(self._with_route_ranks("sparse", sparse_result))
        if isinstance(dense_result, BaseException):
            failures += 1
        else:
            routes.append(self._with_route_ranks("dense", dense_result))
        if failures == 2:
            raise DomainError(
                code="RETRIEVAL_UNAVAILABLE",
                safe_message="all retrieval routes are unavailable",
            )
        fused = self._fusion.fuse(routes)
        return SearchResult(chunks=tuple(fused[:top_k]), degraded=failures > 0)

    async def query(self, request: QueryRequest) -> QueryResult:
        trace_id = new_id("tr")
        started_at = monotonic()
        search = await self.search_only(request.question, request.top_k)
        candidates = list(search.chunks)
        degraded = search.degraded
        if self._reranker is not None and candidates:
            try:
                candidates = await self._reranker.rerank(
                    request.question, candidates, request.top_k
                )
            except Exception:
                degraded = True

        budgeted = self._budgeter.fit(candidates)
        bundle = self._citations.build_prompt_context(budgeted.chunks)
        if not bundle.evidence:
            result = QueryResult(
                answer="知识库中未找到相关证据。",
                evidence=(),
                trace_id=trace_id,
                degraded=degraded,
            )
            await self._record(trace_id, started_at, result, TraceStatus.OK)
            return result

        try:
            async with asyncio.timeout(self._generation_timeout_seconds):
                generated = await self._llm.generate(
                    GenerationRequest(
                        system_prompt=(
                            "仅根据证据回答。每个事实使用 [S数字] 标注来源; "
                            "证据不足时明确说明。"
                        ),
                        prompt=f"问题: {request.question}\n\n证据:\n{bundle.context}",
                        temperature=0.0,
                    )
                )
        except TimeoutError as error:
            await self._record(trace_id, started_at, None, TraceStatus.ERROR)
            raise DomainError(
                code="GENERATION_TIMEOUT",
                safe_message="answer generation timed out",
            ) from error
        if not self._citations.validate_citations(generated.text, bundle):
            raise DomainError(
                code="ANSWER_INVALID_CITATION",
                safe_message="generated answer contains an unknown citation",
            )
        result = QueryResult(
            answer=generated.text,
            evidence=bundle.evidence if request.include_evidence else (),
            trace_id=trace_id,
            degraded=degraded,
        )
        await self._record(trace_id, started_at, result, TraceStatus.OK)
        return result

    async def _record(
        self,
        trace_id: str,
        started_at: float,
        result: QueryResult | None,
        status: TraceStatus,
    ) -> None:
        if self._trace is None:
            return
        await self._trace.record(
            trace_id=trace_id,
            pipeline="query",
            stage="query.complete",
            started_at=started_at,
            status=status,
            attributes={
                "evidence_count": len(result.evidence) if result else 0,
                "degraded": result.degraded if result else True,
            },
        )
