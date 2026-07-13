"""Shared behavioral checks for reranker adapters."""

import json

import pytest

from fakes.models import FakeLLMProvider
from modular_rag.adapters.rerankers.cross_encoder import CrossEncoderReranker
from modular_rag.adapters.rerankers.llm_reranker import LLMReranker
from modular_rag.domain.chunks import Chunk, ScoredChunk
from modular_rag.domain.errors import DomainError


def _candidate(chunk_id: str, text: str, score: float = 0.1) -> ScoredChunk:
    return ScoredChunk(
        chunk=Chunk(
            id=chunk_id,
            document_version_id="version-1",
            text=text,
            retrieval_text=text,
            ordinal=0,
        ),
        score=score,
    )


@pytest.mark.asyncio
async def test_cross_encoder_ranks_in_batches_and_limits_output() -> None:
    batches: list[list[tuple[str, str]]] = []

    def score(pairs: list[tuple[str, str]]) -> list[float]:
        batches.append(pairs)
        return [float(len(text)) for _, text in pairs]

    reranker = CrossEncoderReranker(scorer=score, batch_size=2)
    candidates = [_candidate("a", "x"), _candidate("b", "long"), _candidate("c", "mid")]

    result = await reranker.rerank("question", candidates, top_k=2)

    assert [item.chunk.id for item in result] == ["b", "c"]
    assert [item.score for item in result] == [4.0, 3.0]
    assert [len(batch) for batch in batches] == [2, 1]


@pytest.mark.asyncio
async def test_llm_reranker_accepts_structured_ranking_and_rejects_unknown_ids() -> None:
    llm = FakeLLMProvider(
        responses=[
            json.dumps(
                {
                    "ranking": [
                        {"chunk_id": "b", "score": 0.9},
                        {"chunk_id": "a", "score": 0.7},
                    ]
                }
            )
        ]
    )
    candidates = [_candidate("a", "alpha"), _candidate("b", "beta")]

    result = await LLMReranker(llm=llm).rerank("question", candidates, top_k=2)

    assert [item.chunk.id for item in result] == ["b", "a"]
    assert [item.score for item in result] == [0.9, 0.7]

    invalid_llm = FakeLLMProvider(
        responses=[json.dumps({"ranking": [{"chunk_id": "unknown", "score": 1.0}]})]
    )
    with pytest.raises(DomainError, match="unknown candidate") as exc_info:
        await LLMReranker(llm=invalid_llm).rerank("question", candidates, top_k=2)
    assert exc_info.value.code == "RERANK_INVALID_RESPONSE"


@pytest.mark.asyncio
async def test_llm_reranker_can_fallback_without_duplicating_candidates() -> None:
    llm = FakeLLMProvider(responses=["not-json"])
    candidates = [_candidate("a", "alpha", 0.2), _candidate("b", "beta", 0.8)]

    result = await LLMReranker(llm=llm, failure_mode="passthrough").rerank(
        "question", candidates, top_k=1
    )

    assert [item.chunk.id for item in result] == ["a"]
