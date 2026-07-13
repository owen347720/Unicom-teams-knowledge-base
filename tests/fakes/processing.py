"""Fakes for parsing, chunking, evaluation, and tracing."""

from collections.abc import Sequence
from pathlib import Path

from modular_rag.domain.chunks import Chunk
from modular_rag.domain.evaluations import EvaluationDataset, EvaluationReport
from modular_rag.domain.parsing import ParsedDocument
from modular_rag.domain.traces import TraceEvent


class FakeDocumentParser:
    def __init__(self, *, result: ParsedDocument) -> None:
        self.result = result
        self.sources: list[Path] = []

    async def parse(self, source: Path) -> ParsedDocument:
        self.sources.append(source)
        return self.result


class FakeChunker:
    def __init__(self, *, results: Sequence[Chunk] = ()) -> None:
        self.results = list(results)

    async def split(self, document: ParsedDocument) -> list[Chunk]:
        del document
        return list(self.results)


class FakeEvaluator:
    async def evaluate(self, dataset: EvaluationDataset) -> EvaluationReport:
        return EvaluationReport(
            run_id=f"fake-{dataset.name}",
            dataset_fingerprint="0" * 64,
            settings_fingerprint="0" * 64,
            metrics=(),
        )


class FakeTraceWriter:
    def __init__(self) -> None:
        self.events: list[TraceEvent] = []

    async def write(self, event: TraceEvent) -> None:
        self.events.append(event)
