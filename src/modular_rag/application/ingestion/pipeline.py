"""Reliable document ingestion orchestration."""

import asyncio
from datetime import UTC, datetime
from hashlib import sha256

from modular_rag.application.ingestion.commands import IngestCommand, IngestionResult
from modular_rag.application.ingestion.image_enrichment import EnrichedImage, ImageEnricher
from modular_rag.domain.chunks import Chunk, EmbeddedChunk
from modular_rag.domain.documents import Document, DocumentVersion, IngestionStatus
from modular_rag.domain.errors import DomainError
from modular_rag.domain.ids import stable_id
from modular_rag.domain.models import ImageDescription
from modular_rag.domain.parsing import ParsedDocument
from modular_rag.ports.chunking import Chunker
from modular_rag.ports.models import EmbeddingProvider
from modular_rag.ports.parsing import DocumentParser
from modular_rag.ports.repositories import DocumentRepository, IngestionRepository
from modular_rag.ports.retrieval import SparseIndex, VectorStore


class IngestionPipeline:
    def __init__(
        self,
        *,
        documents: DocumentRepository,
        states: IngestionRepository,
        parser: DocumentParser,
        chunker: Chunker,
        embedding: EmbeddingProvider,
        vector_store: VectorStore,
        sparse_index: SparseIndex,
        pipeline_version: str,
        image_enricher: ImageEnricher | None = None,
    ) -> None:
        self._documents = documents
        self._states = states
        self._parser = parser
        self._chunker = chunker
        self._embedding = embedding
        self._vector_store = vector_store
        self._sparse_index = sparse_index
        self._pipeline_version = pipeline_version
        self._image_enricher = image_enricher

    async def ingest(self, command: IngestCommand) -> IngestionResult:
        if not command.source.is_file():
            raise DomainError(code="SOURCE_NOT_FOUND", safe_message="source file not found")
        source_uri = command.source.resolve().as_uri()
        content = await asyncio.to_thread(command.source.read_bytes)
        content_hash = sha256(content).hexdigest()
        document_id = stable_id("doc", source_uri)
        existing = await self._states.find_version(
            document_id, content_hash, self._pipeline_version
        )
        document = await self._documents.get_document(document_id)
        if existing and existing.status is IngestionStatus.COMPLETED and document:
            chunks = await self._states.get_chunks(existing.id)
            return IngestionResult(document, existing, tuple(chunks), idempotent=True)

        now = datetime.now(UTC)
        document = document or Document(
            id=document_id,
            title=command.title or command.source.stem,
            source_uri=source_uri,
            created_at=now,
        )
        await self._documents.save_document(document)
        version = existing or DocumentVersion(
            id=stable_id("ver", document_id, content_hash, self._pipeline_version),
            document_id=document_id,
            content_hash=content_hash,
            pipeline_version=self._pipeline_version,
            status=IngestionStatus.PENDING,
            created_at=now,
        )
        if existing is None:
            await self._states.save_version(version)

        old_active = await self._states.get_active_version(document_id)
        try:
            await self._states.set_status(version.id, IngestionStatus.PARSING)
            parsed = await self._parser.parse(command.source)
            parsed = ParsedDocument(
                id=version.id,
                title=command.title or parsed.title,
                source_uri=source_uri,
                markdown=parsed.markdown,
                images=parsed.images,
                metadata=parsed.metadata,
            )
            if command.title is None and document.title != parsed.title:
                document = Document(
                    id=document.id,
                    title=parsed.title,
                    source_uri=document.source_uri,
                    created_at=document.created_at,
                )
                await self._documents.save_document(document)
            if self._image_enricher and parsed.images:
                await self._states.set_status(version.id, IngestionStatus.ENRICHING)
                descriptions = await self._image_enricher.enrich(list(parsed.images))
                parsed = _with_image_descriptions(parsed, descriptions)
            await self._states.set_status(version.id, IngestionStatus.CHUNKING)
            raw_chunks = await self._chunker.split(parsed)
            chunks = _normalize_chunks(raw_chunks, document, version)
            await self._states.save_chunks(version.id, chunks)
            await self._states.set_status(version.id, IngestionStatus.INDEXING)
            if chunks:
                vectors = await self._embedding.embed_documents(
                    [chunk.retrieval_text for chunk in chunks]
                )
                await self._vector_store.upsert(
                    [
                        EmbeddedChunk(chunk=chunk, embedding=tuple(vector))
                        for chunk, vector in zip(chunks, vectors, strict=True)
                    ]
                )
            current_chunks = await self._states.list_active_chunks()
            desired = [
                chunk
                for chunk in current_chunks
                if not old_active or chunk.document_version_id != old_active.id
            ] + chunks
            await self._sparse_index.rebuild(desired)
            completed = await self._states.activate_version(version.id)
            if old_active and old_active.id != version.id:
                await self._vector_store.delete(old_active.id)
            return IngestionResult(document, completed, tuple(chunks))
        except Exception:
            await self._states.set_status(version.id, IngestionStatus.FAILED)
            raise

    async def delete(self, document_id: str) -> None:
        version_ids = await self._states.tombstone_document(document_id)
        for version_id in version_ids:
            await self._vector_store.delete(version_id)
        await self._sparse_index.rebuild(await self._states.list_active_chunks())

    async def rebuild_indexes(self) -> None:
        chunks = await self._states.list_active_chunks()
        if chunks:
            vectors = await self._embedding.embed_documents(
                [chunk.retrieval_text for chunk in chunks]
            )
            await self._vector_store.upsert(
                [
                    EmbeddedChunk(chunk=chunk, embedding=tuple(vector))
                    for chunk, vector in zip(chunks, vectors, strict=True)
                ]
            )
        await self._sparse_index.rebuild(chunks)


def _normalize_chunks(
    chunks: list[Chunk], document: Document, version: DocumentVersion
) -> list[Chunk]:
    return [
        Chunk(
            id=stable_id("chk", version.id, str(chunk.ordinal), chunk.id),
            document_version_id=version.id,
            text=chunk.text,
            retrieval_text=chunk.retrieval_text,
            ordinal=chunk.ordinal,
            metadata={
                **dict(chunk.metadata),
                "document_id": document.id,
                "title": document.title,
                "source_uri": document.source_uri,
            },
        )
        for chunk in chunks
    ]


def _with_image_descriptions(
    parsed: ParsedDocument, enriched: list[EnrichedImage]
) -> ParsedDocument:
    sections: list[str] = []
    for item in enriched:
        description = getattr(item, "description", None)
        if isinstance(description, ImageDescription):
            sections.append(f"图片描述: {description.summary}")
            if description.visible_text:
                sections.append(f"图片文字: {description.visible_text}")
    if not sections:
        return parsed
    return ParsedDocument(
        id=parsed.id,
        title=parsed.title,
        source_uri=parsed.source_uri,
        markdown=f"{parsed.markdown.rstrip()}\n\n## 图片信息\n\n" + "\n\n".join(sections),
        images=parsed.images,
        metadata=parsed.metadata,
    )
