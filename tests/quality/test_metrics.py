from pathlib import Path

import pytest

from modular_rag.adapters.evaluators.custom_evaluator import CustomEvaluator
from modular_rag.application.evaluation.datasets import GoldenDataset
from modular_rag.application.evaluation.metrics import (
    hit_rate_at_k,
    mrr,
    ndcg_at_k,
    recall_at_k,
)
from modular_rag.application.query.pipeline import SearchResult
from modular_rag.domain.chunks import Chunk, ScoredChunk

RANKINGS = [["x", "a", "b"], ["c"]]
RELEVANT = [frozenset({"a", "b"}), frozenset({"c"})]


def test_retrieval_metrics_match_hand_calculation() -> None:
    assert hit_rate_at_k(RANKINGS, RELEVANT, k=2) == pytest.approx(1.0)
    assert recall_at_k(RANKINGS, RELEVANT, k=2) == pytest.approx(0.75)
    assert mrr(RANKINGS, RELEVANT) == pytest.approx(0.75)
    assert ndcg_at_k(RANKINGS, RELEVANT, k=2) == pytest.approx(0.6934264)


def test_metrics_reject_mismatched_or_empty_input() -> None:
    with pytest.raises(ValueError, match="same non-zero length"):
        hit_rate_at_k([], [], k=2)
    with pytest.raises(ValueError, match="same non-zero length"):
        recall_at_k([["a"]], [], k=2)
    with pytest.raises(ValueError, match="at least 1"):
        ndcg_at_k([["a"]], [frozenset({"a"})], k=0)


class GoldenSearch:
    async def search_only(self, question: str, top_k: int = 8) -> SearchResult:
        ids = ["a", "x"] if question == "alpha?" else ["c"]
        chunks = tuple(
            ScoredChunk(
                chunk=Chunk(chunk_id, "v1", chunk_id, chunk_id, index),
                score=1.0 / (index + 1),
            )
            for index, chunk_id in enumerate(ids[:top_k])
        )
        return SearchResult(chunks, degraded=False)


@pytest.mark.asyncio
async def test_custom_evaluator_reports_metrics_and_stable_fingerprints() -> None:
    dataset_path = Path(__file__).parents[1] / "golden" / "retrieval.jsonl"
    dataset = GoldenDataset.from_jsonl(dataset_path, name="retrieval-baseline")
    evaluator = CustomEvaluator(
        search=GoldenSearch(),
        top_k=2,
        settings_fingerprint="f" * 64,
    )

    first = await evaluator.evaluate(dataset.to_domain())
    second = await evaluator.evaluate(dataset.to_domain())

    metrics = {item.name: item.value for item in first.metrics}
    assert metrics == {
        "hit_rate@2": pytest.approx(1.0),
        "recall@2": pytest.approx(0.75),
        "mrr": pytest.approx(1.0),
        "ndcg@2": pytest.approx(0.8065736),
    }
    assert len(first.dataset_fingerprint) == 64
    assert first.dataset_fingerprint == second.dataset_fingerprint
    assert first.settings_fingerprint == "f" * 64
    assert first.run_id != second.run_id
