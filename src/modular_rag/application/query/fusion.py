"""Reciprocal Rank Fusion for heterogeneous retrieval routes."""

from collections.abc import Sequence
from dataclasses import dataclass, field

from modular_rag.domain.chunks import Chunk, ScoredChunk


@dataclass(slots=True)
class _Candidate:
    chunk: Chunk
    score: float = 0.0
    ranks: dict[str, int] = field(default_factory=dict)


class RRFFusion:
    def __init__(self, *, rrf_k: int = 60) -> None:
        if rrf_k < 1:
            raise ValueError("rrf_k must be at least 1")
        self._rrf_k = rrf_k

    def fuse(self, routes: Sequence[Sequence[ScoredChunk]]) -> list[ScoredChunk]:
        candidates: dict[str, _Candidate] = {}
        for route_index, route in enumerate(routes):
            for position, item in enumerate(route, start=1):
                candidate = candidates.setdefault(item.chunk.id, _Candidate(chunk=item.chunk))
                rank = next(iter(item.ranks.values()), position)
                route_name = next(iter(item.ranks.keys()), f"route_{route_index}")
                candidate.score += 1 / (self._rrf_k + rank)
                candidate.ranks[route_name] = rank
        ordered = sorted(candidates.values(), key=lambda item: (-item.score, item.chunk.id))
        return [
            ScoredChunk(chunk=item.chunk, score=item.score, ranks=item.ranks) for item in ordered
        ]
