"""Sparse and dense retrieval ports."""

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from modular_rag.domain.chunks import Chunk, EmbeddedChunk, ScoredChunk, UpsertResult


@runtime_checkable
class SparseRetriever(Protocol):
    async def search(self, query: str, top_k: int) -> list[ScoredChunk]: ...


@runtime_checkable
class SparseIndex(Protocol):
    async def rebuild(self, chunks: list[Chunk]) -> None: ...

    async def delete(self, document_version_id: str) -> None: ...


@runtime_checkable
class VectorStore(Protocol):
    async def upsert(self, chunks: Sequence[EmbeddedChunk]) -> UpsertResult: ...

    async def search(self, embedding: Sequence[float], top_k: int) -> list[ScoredChunk]: ...

    async def delete(self, document_version_id: str) -> None: ...
