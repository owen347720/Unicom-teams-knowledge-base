"""Cross-encoder reranker with an injectable local scoring function."""

import asyncio
from collections.abc import Callable, Sequence

from modular_rag.domain.chunks import ScoredChunk
from modular_rag.domain.errors import DomainError

CrossEncoderScorer = Callable[[list[tuple[str, str]]], Sequence[float]]


class CrossEncoderReranker:
    """Score query/chunk pairs in bounded batches without blocking the event loop."""

    def __init__(self, *, scorer: CrossEncoderScorer, batch_size: int = 16) -> None:
        if batch_size < 1:
            raise ValueError("batch_size must be at least 1")
        self._scorer = scorer
        self._batch_size = batch_size

    async def rerank(
        self,
        query: str,
        chunks: Sequence[ScoredChunk],
        top_k: int,
    ) -> list[ScoredChunk]:
        if top_k < 1:
            raise ValueError("top_k must be at least 1")
        scores: list[float] = []
        for start in range(0, len(chunks), self._batch_size):
            batch = list(chunks[start : start + self._batch_size])
            pairs = [(query, item.chunk.retrieval_text) for item in batch]
            batch_scores = list(await asyncio.to_thread(self._scorer, pairs))
            if len(batch_scores) != len(batch):
                raise DomainError(
                    code="RERANK_SCORE_COUNT_MISMATCH",
                    safe_message="cross-encoder returned an unexpected score count",
                )
            scores.extend(float(score) for score in batch_scores)

        ranked = [
            ScoredChunk(chunk=item.chunk, score=score, ranks=item.ranks)
            for item, score in zip(chunks, scores, strict=True)
        ]
        return sorted(ranked, key=lambda item: (-item.score, item.chunk.id))[:top_k]
