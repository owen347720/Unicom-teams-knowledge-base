"""Small deterministic benchmark for the in-process RRF hot path."""

from dataclasses import dataclass
from time import perf_counter

from modular_rag.application.query.fusion import RRFFusion
from modular_rag.domain.chunks import Chunk, ScoredChunk


@dataclass(frozen=True, slots=True)
class BenchmarkResult:
    name: str
    iterations: int
    candidate_count: int
    elapsed_seconds: float
    operations_per_second: float


def run_benchmark(*, iterations: int = 1000, candidate_count: int = 100) -> BenchmarkResult:
    """Measure two-route RRF fusion without model or network variance."""

    if iterations < 1 or candidate_count < 1:
        raise ValueError("iterations and candidate_count must be positive")
    sparse = _route("sparse", candidate_count)
    dense = list(reversed(_route("dense", candidate_count)))
    fusion = RRFFusion(rrf_k=60)
    started = perf_counter()
    for _ in range(iterations):
        fusion.fuse([sparse, dense])
    elapsed = perf_counter() - started
    return BenchmarkResult(
        name="rrf_fusion",
        iterations=iterations,
        candidate_count=candidate_count,
        elapsed_seconds=elapsed,
        operations_per_second=iterations / elapsed,
    )


def _route(name: str, candidate_count: int) -> list[ScoredChunk]:
    return [
        ScoredChunk(
            chunk=Chunk(
                id=f"chunk_{index}",
                document_version_id="benchmark",
                text="benchmark evidence",
                retrieval_text="benchmark evidence",
                ordinal=index,
            ),
            score=float(candidate_count - index),
            ranks={name: index + 1},
        )
        for index in range(candidate_count)
    ]
