from pathlib import Path

import pytest

from modular_rag.adapters.vectorstores.chroma_store import ChromaVectorStore
from modular_rag.domain.chunks import Chunk, EmbeddedChunk
from modular_rag.domain.errors import DomainError


def _embedded(chunk_id: str, embedding: tuple[float, ...]) -> EmbeddedChunk:
    return EmbeddedChunk(
        chunk=Chunk(
            id=chunk_id,
            document_version_id="ver_1",
            text=f"text-{chunk_id}",
            retrieval_text=f"Guide\ntext-{chunk_id}",
            ordinal=0,
            metadata={"page": 1},
        ),
        embedding=embedding,
    )


@pytest.mark.asyncio
async def test_chroma_store_is_idempotent_and_persistent(tmp_path: Path) -> None:
    store = ChromaVectorStore(
        path=tmp_path / "chroma",
        collection_name="knowledge",
        embedding_fingerprint="embed-v1-3d",
    )
    chunk = _embedded("chk_1", (1.0, 0.0, 0.0))

    first = await store.upsert([chunk])
    second = await store.upsert([chunk])

    reopened = ChromaVectorStore(
        path=tmp_path / "chroma",
        collection_name="knowledge",
        embedding_fingerprint="embed-v1-3d",
    )
    matches = await reopened.search((1.0, 0.0, 0.0), top_k=1)

    assert first.created == 1
    assert second.updated == 1
    assert matches[0].chunk.id == "chk_1"
    assert matches[0].chunk.text == "text-chk_1"

    await reopened.delete("ver_1")
    assert await reopened.search((1.0, 0.0, 0.0), top_k=1) == []


def test_chroma_store_rejects_embedding_fingerprint_change(tmp_path: Path) -> None:
    ChromaVectorStore(
        path=tmp_path / "chroma",
        collection_name="knowledge",
        embedding_fingerprint="embed-v1-3d",
    )

    with pytest.raises(DomainError) as error:
        ChromaVectorStore(
            path=tmp_path / "chroma",
            collection_name="knowledge",
            embedding_fingerprint="embed-v2-4d",
        )

    assert error.value.code == "VECTORSTORE_FINGERPRINT_MISMATCH"
