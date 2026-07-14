"""Dependency-free binary relevance retrieval metrics."""

import math
from collections.abc import Sequence, Set


def _validate(
    rankings: Sequence[Sequence[str]], relevant: Sequence[Set[str]], k: int | None = None
) -> None:
    if not rankings or len(rankings) != len(relevant):
        raise ValueError("rankings and relevant sets must have the same non-zero length")
    if k is not None and k < 1:
        raise ValueError("k must be at least 1")


def hit_rate_at_k(
    rankings: Sequence[Sequence[str]], relevant: Sequence[Set[str]], *, k: int
) -> float:
    _validate(rankings, relevant, k)
    hits = sum(
        bool(set(ranking[:k]) & expected)
        for ranking, expected in zip(rankings, relevant, strict=True)
    )
    return hits / len(rankings)


def recall_at_k(
    rankings: Sequence[Sequence[str]], relevant: Sequence[Set[str]], *, k: int
) -> float:
    _validate(rankings, relevant, k)
    recalls = [
        len(set(ranking[:k]) & expected) / len(expected) if expected else 0.0
        for ranking, expected in zip(rankings, relevant, strict=True)
    ]
    return sum(recalls) / len(recalls)


def mrr(rankings: Sequence[Sequence[str]], relevant: Sequence[Set[str]]) -> float:
    _validate(rankings, relevant)
    reciprocal_ranks: list[float] = []
    for ranking, expected in zip(rankings, relevant, strict=True):
        rank = next(
            (index for index, chunk_id in enumerate(ranking, start=1) if chunk_id in expected),
            None,
        )
        reciprocal_ranks.append(1 / rank if rank else 0.0)
    return sum(reciprocal_ranks) / len(reciprocal_ranks)


def ndcg_at_k(
    rankings: Sequence[Sequence[str]], relevant: Sequence[Set[str]], *, k: int
) -> float:
    _validate(rankings, relevant, k)
    scores: list[float] = []
    for ranking, expected in zip(rankings, relevant, strict=True):
        dcg = sum(
            1 / math.log2(rank + 1)
            for rank, chunk_id in enumerate(ranking[:k], start=1)
            if chunk_id in expected
        )
        ideal_hits = min(len(expected), k)
        ideal_dcg = sum(1 / math.log2(rank + 1) for rank in range(1, ideal_hits + 1))
        scores.append(dcg / ideal_dcg if ideal_dcg else 0.0)
    return sum(scores) / len(scores)
