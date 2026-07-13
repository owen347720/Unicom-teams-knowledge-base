import pytest

from modular_rag.application.query.fusion import RRFFusion
from modular_rag.domain.chunks import Chunk, ScoredChunk


def _scored(chunk_id: str, score: float, route: str, rank: int) -> ScoredChunk:
    return ScoredChunk(
        chunk=Chunk(
            id=chunk_id,
            document_version_id="ver_1",
            text=chunk_id,
            retrieval_text=chunk_id,
            ordinal=0,
        ),
        score=score,
        ranks={route: rank},
    )


def test_rrf_matches_hand_calculation_and_deduplicates() -> None:
    sparse = [_scored("shared", 10, "sparse", 1), _scored("sparse", 9, "sparse", 2)]
    dense = [_scored("dense", 0.9, "dense", 1), _scored("shared", 0.8, "dense", 2)]

    results = RRFFusion(rrf_k=60).fuse([sparse, dense])

    assert [item.chunk.id for item in results] == ["shared", "dense", "sparse"]
    assert results[0].score == pytest.approx(1 / 61 + 1 / 62)
    assert results[0].ranks == {"sparse": 1, "dense": 2}


def test_rrf_handles_empty_or_single_route_deterministically() -> None:
    route = [_scored("b", 100, "sparse", 1), _scored("a", 1, "sparse", 1)]

    results = RRFFusion(rrf_k=60).fuse([[], route])

    assert [item.chunk.id for item in results] == ["a", "b"]
    assert RRFFusion(rrf_k=60).fuse([]) == []

