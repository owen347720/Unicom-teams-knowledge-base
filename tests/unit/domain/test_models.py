from dataclasses import FrozenInstanceError
from datetime import UTC, datetime

import pytest

from modular_rag.domain.chunks import Chunk, ScoredChunk
from modular_rag.domain.documents import Document, DocumentVersion, IngestionStatus
from modular_rag.domain.evaluations import EvaluationReport, MetricResult
from modular_rag.domain.queries import Evidence, QueryRequest, QueryResult
from modular_rag.domain.traces import TraceEvent, TraceStatus


def test_document_and_chunk_models_are_immutable() -> None:
    created_at = datetime.now(UTC)
    document = Document(
        id="doc_1",
        title="Guide",
        source_uri="file:///guide.pdf",
        created_at=created_at,
    )
    version = DocumentVersion(
        id="ver_1",
        document_id=document.id,
        content_hash="a" * 64,
        pipeline_version="v1",
        status=IngestionStatus.PENDING,
        created_at=created_at,
    )
    chunk = Chunk(
        id="chk_1",
        document_version_id=version.id,
        text="original",
        retrieval_text="Guide > original",
        ordinal=0,
        metadata={"page": 1},
    )

    assert chunk.metadata["page"] == 1
    with pytest.raises(FrozenInstanceError):
        chunk.text = "changed"  # type: ignore[misc]


def test_query_and_evaluation_models_have_stable_serializable_shapes() -> None:
    chunk = Chunk(
        id="chk_1",
        document_version_id="ver_1",
        text="answer source",
        retrieval_text="answer source",
        ordinal=0,
    )
    scored = ScoredChunk(chunk=chunk, score=0.8, ranks={"dense": 1})
    request = QueryRequest(question="What?", top_k=5)
    evidence = Evidence(
        chunk_id=chunk.id,
        document_id="doc_1",
        title="Guide",
        page=1,
        score=scored.score,
    )
    result = QueryResult(answer="Answer", evidence=(evidence,), trace_id="tr_1")
    report = EvaluationReport(
        run_id="eval_1",
        dataset_fingerprint="f" * 64,
        settings_fingerprint="s" * 64,
        metrics=(MetricResult(name="mrr", value=0.8),),
    )

    assert request.question == "What?"
    assert result.evidence[0].chunk_id == "chk_1"
    assert report.metrics[0].value == 0.8


def test_trace_event_carries_parent_child_context() -> None:
    event = TraceEvent(
        timestamp=datetime.now(UTC),
        trace_id="tr_1",
        span_id="sp_2",
        parent_span_id="sp_1",
        pipeline="query",
        stage="rrf_fusion",
        status=TraceStatus.OK,
        duration_ms=12.4,
        attributes={"output_count": 4},
    )

    assert event.parent_span_id == "sp_1"
    assert event.attributes["output_count"] == 4


@pytest.mark.parametrize(
    ("question", "top_k"),
    [("", 5), ("   ", 5), ("valid", 0)],
)
def test_query_request_rejects_invalid_input(question: str, top_k: int) -> None:
    with pytest.raises(ValueError):
        QueryRequest(question=question, top_k=top_k)
