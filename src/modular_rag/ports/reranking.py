"""Candidate reranking port."""

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from modular_rag.domain.chunks import ScoredChunk


@runtime_checkable
class Reranker(Protocol):
    async def rerank(
        self,
        query: str,
        chunks: Sequence[ScoredChunk],
        top_k: int,
    ) -> list[ScoredChunk]: ...
