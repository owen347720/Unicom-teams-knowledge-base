"""In-memory retrieval and reranking fakes."""

from collections.abc import Sequence

from modular_rag.domain.chunks import EmbeddedChunk, ScoredChunk, UpsertResult


class FakeVectorStore:
    def __init__(self) -> None:
        self._chunks: dict[str, EmbeddedChunk] = {}

    async def upsert(self, chunks: Sequence[EmbeddedChunk]) -> UpsertResult:
        created = sum(chunk.chunk.id not in self._chunks for chunk in chunks)
        for chunk in chunks:
            self._chunks[chunk.chunk.id] = chunk
        return UpsertResult(created=created, updated=len(chunks) - created)

    async def search(self, embedding: Sequence[float], top_k: int) -> list[ScoredChunk]:
        scored = [
            ScoredChunk(
                chunk=item.chunk,
                score=sum(
                    left * right for left, right in zip(embedding, item.embedding, strict=False)
                ),
            )
            for item in self._chunks.values()
        ]
        return sorted(scored, key=lambda item: item.score, reverse=True)[:top_k]

    async def delete(self, document_version_id: str) -> None:
        self._chunks = {
            chunk_id: item
            for chunk_id, item in self._chunks.items()
            if item.chunk.document_version_id != document_version_id
        }


class FakeSparseRetriever:
    def __init__(self, *, results: Sequence[ScoredChunk] = ()) -> None:
        self.results = list(results)

    async def search(self, query: str, top_k: int) -> list[ScoredChunk]:
        del query
        return self.results[:top_k]


class FakeReranker:
    async def rerank(
        self,
        query: str,
        chunks: Sequence[ScoredChunk],
        top_k: int,
    ) -> list[ScoredChunk]:
        del query
        return sorted(chunks, key=lambda item: item.score, reverse=True)[:top_k]
