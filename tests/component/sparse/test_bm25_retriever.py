from pathlib import Path

import pytest

from modular_rag.adapters.sparse_retrievers.bm25_retriever import BM25Retriever, tokenize
from modular_rag.domain.chunks import Chunk
from modular_rag.domain.errors import DomainError


def _chunk(chunk_id: str, text: str) -> Chunk:
    return Chunk(
        id=chunk_id,
        document_version_id="ver_1",
        text=text,
        retrieval_text=text,
        ordinal=0,
    )


@pytest.mark.asyncio
async def test_bm25_ranking_persists_across_restarts(tmp_path: Path) -> None:
    snapshot = tmp_path / "bm25.json"
    retriever = BM25Retriever(snapshot)
    await retriever.rebuild(
        [
            _chunk("python", "Python async programming guide"),
            _chunk("cooking", "Cooking noodles guide"),
        ]
    )

    first = await retriever.search("Python programming", top_k=2)
    reopened = BM25Retriever(snapshot)
    second = await reopened.search("Python programming", top_k=2)

    assert first[0].chunk.id == "python"
    assert [item.chunk.id for item in second] == [item.chunk.id for item in first]
    assert first[0].ranks["sparse"] == 1


def test_tokenizer_supports_case_insensitive_english_and_chinese_bigrams() -> None:
    tokens = tokenize("Python 检索系统")

    assert "python" in tokens
    assert "检索" in tokens
    assert "索系" in tokens


@pytest.mark.asyncio
async def test_corrupted_snapshot_has_stable_error(tmp_path: Path) -> None:
    snapshot = tmp_path / "bm25.json"
    snapshot.write_text("not-json", encoding="utf-8")

    with pytest.raises(DomainError) as error:
        BM25Retriever(snapshot)

    assert error.value.code == "BM25_SNAPSHOT_CORRUPTED"
