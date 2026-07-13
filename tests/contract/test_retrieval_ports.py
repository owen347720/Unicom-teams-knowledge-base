import pytest

from fakes.retrieval import FakeReranker, FakeSparseRetriever, FakeVectorStore
from modular_rag.domain.chunks import Chunk, EmbeddedChunk, ScoredChunk
from modular_rag.ports.reranking import Reranker
from modular_rag.ports.retrieval import SparseRetriever, VectorStore


def _chunk(chunk_id: str, text: str) -> Chunk:
    return Chunk(
        id=chunk_id,
        document_version_id="ver_1",
        text=text,
        retrieval_text=text,
        ordinal=0,
    )


@pytest.mark.asyncio
async def test_fake_vector_store_upserts_searches_and_deletes() -> None:
    store = FakeVectorStore()
    embedded = EmbeddedChunk(chunk=_chunk("chk_1", "alpha"), embedding=(1.0, 0.0))

    result = await store.upsert([embedded])
    matches = await store.search([1.0, 0.0], top_k=1)
    await store.delete("ver_1")

    assert isinstance(store, VectorStore)
    assert result.created == 1
    assert matches[0].chunk.id == "chk_1"
    assert await store.search([1.0, 0.0], top_k=1) == []


@pytest.mark.asyncio
async def test_fake_sparse_retriever_and_reranker_match_ports() -> None:
    low = ScoredChunk(chunk=_chunk("chk_1", "alpha"), score=0.2)
    high = ScoredChunk(chunk=_chunk("chk_2", "beta"), score=0.9)
    sparse = FakeSparseRetriever(results=[low, high])
    reranker = FakeReranker()

    matches = await sparse.search("query", top_k=2)
    reranked = await reranker.rerank("query", matches, top_k=1)

    assert isinstance(sparse, SparseRetriever)
    assert isinstance(reranker, Reranker)
    assert reranked == [high]
