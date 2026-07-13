from pathlib import Path

import pytest

from fakes.processing import FakeChunker, FakeDocumentParser, FakeEvaluator, FakeTraceWriter
from modular_rag.domain.chunks import Chunk
from modular_rag.domain.evaluations import EvaluationDataset
from modular_rag.domain.parsing import ParsedDocument
from modular_rag.ports.chunking import Chunker
from modular_rag.ports.evaluation import Evaluator
from modular_rag.ports.parsing import DocumentParser
from modular_rag.ports.tracing import TraceWriter


@pytest.mark.asyncio
async def test_parser_and_chunker_fakes_match_ports() -> None:
    document = ParsedDocument(
        id="parsed_1",
        title="Guide",
        source_uri="file:///guide.pdf",
        markdown="# Guide",
    )
    chunk = Chunk(
        id="chk_1",
        document_version_id="ver_1",
        text="Guide",
        retrieval_text="Guide",
        ordinal=0,
    )
    parser = FakeDocumentParser(result=document)
    chunker = FakeChunker(results=[chunk])

    parsed = await parser.parse(Path("guide.pdf"))
    chunks = await chunker.split(parsed)

    assert isinstance(parser, DocumentParser)
    assert isinstance(chunker, Chunker)
    assert chunks == [chunk]


@pytest.mark.asyncio
async def test_evaluator_and_trace_writer_fakes_match_ports() -> None:
    evaluator = FakeEvaluator()
    writer = FakeTraceWriter()

    report = await evaluator.evaluate(EvaluationDataset(name="empty", samples=()))

    assert isinstance(evaluator, Evaluator)
    assert isinstance(writer, TraceWriter)
    assert report.metrics == ()
    assert writer.events == []
