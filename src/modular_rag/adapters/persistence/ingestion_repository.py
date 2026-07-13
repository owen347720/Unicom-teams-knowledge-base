"""SQLite source-of-truth repository for ingestion versions and chunks."""

import json
from collections.abc import Sequence
from datetime import datetime
from typing import Any, cast

from sqlalchemy import delete, select, update

from modular_rag.adapters.persistence.database import SessionFactory
from modular_rag.adapters.persistence.models import (
    ChunkRecord,
    DocumentRecord,
    DocumentVersionRecord,
)
from modular_rag.domain.chunks import Chunk
from modular_rag.domain.documents import DocumentVersion, IngestionStatus
from modular_rag.domain.errors import DomainError


class SqliteIngestionRepository:
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    async def save_version(self, version: DocumentVersion) -> None:
        async with self._session_factory() as session, session.begin():
            await session.merge(
                DocumentVersionRecord(
                    id=version.id,
                    document_id=version.document_id,
                    content_hash=version.content_hash,
                    pipeline_version=version.pipeline_version,
                    status=version.status.value,
                    created_at=version.created_at.isoformat(),
                    is_active=False,
                )
            )

    async def find_version(
        self, document_id: str, content_hash: str, pipeline_version: str
    ) -> DocumentVersion | None:
        async with self._session_factory() as session:
            statement = select(DocumentVersionRecord).where(
                DocumentVersionRecord.document_id == document_id,
                DocumentVersionRecord.content_hash == content_hash,
                DocumentVersionRecord.pipeline_version == pipeline_version,
            )
            record = (await session.scalars(statement)).first()
            return self._version(record) if record else None

    async def find_version_for_source(
        self, source_uri: str, *, pipeline_version: str
    ) -> DocumentVersion | None:
        async with self._session_factory() as session:
            statement = (
                select(DocumentVersionRecord)
                .join(DocumentRecord, DocumentRecord.id == DocumentVersionRecord.document_id)
                .where(
                    DocumentRecord.source_uri == source_uri,
                    DocumentVersionRecord.pipeline_version == pipeline_version,
                )
                .order_by(DocumentVersionRecord.created_at.desc())
            )
            record = (await session.scalars(statement)).first()
            return self._version(record) if record else None

    async def set_status(
        self, version_id: str, status: IngestionStatus
    ) -> DocumentVersion:
        async with self._session_factory() as session, session.begin():
            await session.execute(
                update(DocumentVersionRecord)
                .where(DocumentVersionRecord.id == version_id)
                .values(status=status.value)
            )
            record = await session.get(DocumentVersionRecord, version_id)
            if record is None:
                raise self._not_found(version_id)
            return self._version(record)

    async def save_chunks(self, version_id: str, chunks: Sequence[Chunk]) -> None:
        async with self._session_factory() as session, session.begin():
            await session.execute(
                delete(ChunkRecord).where(ChunkRecord.document_version_id == version_id)
            )
            session.add_all(
                [
                    ChunkRecord(
                        id=chunk.id,
                        document_version_id=version_id,
                        text=chunk.text,
                        retrieval_text=chunk.retrieval_text,
                        ordinal=chunk.ordinal,
                        metadata_json=json.dumps(dict(chunk.metadata), ensure_ascii=False),
                    )
                    for chunk in chunks
                ]
            )

    async def get_chunks(self, version_id: str) -> list[Chunk]:
        async with self._session_factory() as session:
            records = (
                await session.scalars(
                    select(ChunkRecord)
                    .where(ChunkRecord.document_version_id == version_id)
                    .order_by(ChunkRecord.ordinal)
                )
            ).all()
            return [self._chunk(record) for record in records]

    async def list_active_chunks(self) -> list[Chunk]:
        async with self._session_factory() as session:
            records = (
                await session.scalars(
                    select(ChunkRecord)
                    .join(
                        DocumentVersionRecord,
                        DocumentVersionRecord.id == ChunkRecord.document_version_id,
                    )
                    .where(
                        DocumentVersionRecord.is_active.is_(True),
                        DocumentVersionRecord.status == IngestionStatus.COMPLETED.value,
                    )
                    .order_by(ChunkRecord.id)
                )
            ).all()
            return [self._chunk(record) for record in records]

    async def activate_version(self, version_id: str) -> DocumentVersion:
        async with self._session_factory() as session, session.begin():
            record = await session.get(DocumentVersionRecord, version_id)
            if record is None:
                raise self._not_found(version_id)
            await session.execute(
                update(DocumentVersionRecord)
                .where(DocumentVersionRecord.document_id == record.document_id)
                .values(is_active=False)
            )
            record.is_active = True
            record.status = IngestionStatus.COMPLETED.value
            await session.flush()
            return self._version(record)

    async def get_active_version(self, document_id: str) -> DocumentVersion | None:
        async with self._session_factory() as session:
            statement = select(DocumentVersionRecord).where(
                DocumentVersionRecord.document_id == document_id,
                DocumentVersionRecord.is_active.is_(True),
                DocumentVersionRecord.status == IngestionStatus.COMPLETED.value,
            )
            record = (await session.scalars(statement)).first()
            return self._version(record) if record else None

    async def tombstone_document(self, document_id: str) -> list[str]:
        async with self._session_factory() as session, session.begin():
            records = (
                await session.scalars(
                    select(DocumentVersionRecord).where(
                        DocumentVersionRecord.document_id == document_id,
                        DocumentVersionRecord.is_active.is_(True),
                    )
                )
            ).all()
            version_ids = [record.id for record in records]
            for record in records:
                record.is_active = False
                record.status = IngestionStatus.TOMBSTONED.value
            return version_ids

    @staticmethod
    def _version(record: DocumentVersionRecord) -> DocumentVersion:
        return DocumentVersion(
            id=record.id,
            document_id=record.document_id,
            content_hash=record.content_hash,
            pipeline_version=record.pipeline_version,
            status=IngestionStatus(record.status),
            created_at=datetime.fromisoformat(record.created_at),
        )

    @staticmethod
    def _chunk(record: ChunkRecord) -> Chunk:
        return Chunk(
            id=record.id,
            document_version_id=record.document_version_id,
            text=record.text,
            retrieval_text=record.retrieval_text,
            ordinal=record.ordinal,
            metadata=cast(dict[str, Any], json.loads(record.metadata_json)),
        )

    @staticmethod
    def _not_found(version_id: str) -> DomainError:
        return DomainError(
            code="DOCUMENT_VERSION_NOT_FOUND",
            safe_message="document version not found",
            details={"version_id": version_id},
        )
