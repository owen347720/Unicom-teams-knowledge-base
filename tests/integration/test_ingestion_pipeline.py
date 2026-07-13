from pathlib import Path

import pytest

from fakes.models import FakeEmbeddingProvider
from fakes.processing import FakeChunker, FakeDocumentParser
from fakes.retrieval import FakeVectorStore
from modular_rag.adapters.persistence.database import Database
from modular_rag.adapters.persistence.document_repository import SqliteDocumentRepository
from modular_rag.adapters.persistence.ingestion_repository import SqliteIngestionRepository
from modular_rag.application.ingestion.commands import IngestCommand
from modular_rag.application.ingestion.pipeline import IngestionPipeline
from modular_rag.application.ingestion.service import IngestionService
from modular_rag.domain.chunks import Chunk
from modular_rag.domain.documents import IngestionStatus
from modular_rag.domain.errors import DomainError
from modular_rag.domain.parsing import ParsedDocument


class FakeSparseIndex:
    def __init__(self) -> None:
        self.chunks: list[Chunk] = []
        self.rebuild_calls = 0

    async def rebuild(self, chunks: list[Chunk]) -> None:
        self.rebuild_calls += 1
        self.chunks = list(chunks)

    async def delete(self, document_version_id: str) -> None:
        self.chunks = [
            chunk for chunk in self.chunks if chunk.document_version_id != document_version_id
        ]


class FailingVectorStore(FakeVectorStore):
    def __init__(self) -> None:
        super().__init__()
        self.fail = True

    async def upsert(self, chunks):  # type: ignore[no-untyped-def]
        if self.fail:
            raise DomainError(code="VECTOR_DOWN", safe_message="vector unavailable")
        return await super().upsert(chunks)


def _parsed(source: Path) -> ParsedDocument:
    return ParsedDocument(
        id="parsed-original",
        title="Guide",
        source_uri=source.resolve().as_uri(),
        markdown="# Guide\n\nKnowledge base content.",
    )


def _chunk() -> Chunk:
    return Chunk(
        id="temporary-chunk",
        document_version_id="temporary-version",
        text="Knowledge base content.",
        retrieval_text="Guide\nKnowledge base content.",
        ordinal=0,
    )


@pytest.mark.asyncio
async def test_ingestion_is_idempotent_and_switches_active_version(tmp_path: Path) -> None:
    source = tmp_path / "guide.pdf"
    source.write_bytes(b"version one")
    database = Database(tmp_path / "rag.sqlite3")
    await database.create_schema()
    documents = SqliteDocumentRepository(database.session_factory)
    states = SqliteIngestionRepository(database.session_factory)
    parser = FakeDocumentParser(result=_parsed(source))
    sparse = FakeSparseIndex()
    service = IngestionService(
        IngestionPipeline(
            documents=documents,
            states=states,
            parser=parser,
            chunker=FakeChunker(results=[_chunk()]),
            embedding=FakeEmbeddingProvider(),
            vector_store=FakeVectorStore(),
            sparse_index=sparse,
            pipeline_version="v1",
        )
    )

    first = await service.ingest(IngestCommand(source=source))
    duplicate = await service.ingest(IngestCommand(source=source))
    source.write_bytes(b"version two")
    second = await service.ingest(IngestCommand(source=source))
    active = await states.get_active_version(first.document.id)
    await database.dispose()

    assert not first.idempotent
    assert duplicate.idempotent
    assert duplicate.version.id == first.version.id
    assert len(parser.sources) == 2
    assert second.version.id != first.version.id
    assert active == second.version
    assert all(chunk.document_version_id == second.version.id for chunk in sparse.chunks)


@pytest.mark.asyncio
async def test_failed_ingestion_persists_checkpoint_and_retry_recovers(tmp_path: Path) -> None:
    source = tmp_path / "guide.pdf"
    source.write_bytes(b"retry content")
    database = Database(tmp_path / "rag.sqlite3")
    await database.create_schema()
    states = SqliteIngestionRepository(database.session_factory)
    vector = FailingVectorStore()
    service = IngestionService(
        IngestionPipeline(
            documents=SqliteDocumentRepository(database.session_factory),
            states=states,
            parser=FakeDocumentParser(result=_parsed(source)),
            chunker=FakeChunker(results=[_chunk()]),
            embedding=FakeEmbeddingProvider(),
            vector_store=vector,
            sparse_index=FakeSparseIndex(),
            pipeline_version="v1",
        )
    )

    with pytest.raises(DomainError, match="vector unavailable"):
        await service.ingest(IngestCommand(source=source))
    failed = await states.find_version_for_source(
        source.resolve().as_uri(), pipeline_version="v1"
    )
    assert failed is not None and failed.status is IngestionStatus.FAILED

    vector.fail = False
    recovered = await service.retry(IngestCommand(source=source))
    active = await states.get_active_version(recovered.document.id)
    await database.dispose()

    assert recovered.version.status is IngestionStatus.COMPLETED
    assert active == recovered.version


@pytest.mark.asyncio
async def test_delete_and_rebuild_indexes_use_only_active_chunks(tmp_path: Path) -> None:
    source = tmp_path / "guide.pdf"
    source.write_bytes(b"content")
    database = Database(tmp_path / "rag.sqlite3")
    await database.create_schema()
    states = SqliteIngestionRepository(database.session_factory)
    vector = FakeVectorStore()
    sparse = FakeSparseIndex()
    service = IngestionService(
        IngestionPipeline(
            documents=SqliteDocumentRepository(database.session_factory),
            states=states,
            parser=FakeDocumentParser(result=_parsed(source)),
            chunker=FakeChunker(results=[_chunk()]),
            embedding=FakeEmbeddingProvider(),
            vector_store=vector,
            sparse_index=sparse,
            pipeline_version="v1",
        )
    )
    ingested = await service.ingest(IngestCommand(source=source))

    await service.rebuild_indexes()
    assert sparse.chunks
    await service.delete(ingested.document.id)
    await service.rebuild_indexes()
    active = await states.get_active_version(ingested.document.id)
    await database.dispose()

    assert active is None
    assert sparse.chunks == []
