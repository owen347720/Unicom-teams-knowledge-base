"""SQLite implementation of the document repository."""

from datetime import datetime

from sqlalchemy import select

from modular_rag.adapters.persistence.database import SessionFactory
from modular_rag.adapters.persistence.models import DocumentRecord
from modular_rag.domain.documents import Document


class SqliteDocumentRepository:
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    async def save_document(self, document: Document) -> None:
        async with self._session_factory() as session, session.begin():
            await session.merge(
                DocumentRecord(
                    id=document.id,
                    title=document.title,
                    source_uri=document.source_uri,
                    created_at=document.created_at.isoformat(),
                )
            )

    async def get_document(self, document_id: str) -> Document | None:
        async with self._session_factory() as session:
            record = await session.get(DocumentRecord, document_id)
            return self._to_domain(record) if record is not None else None

    async def list_documents(self, *, limit: int, offset: int) -> list[Document]:
        async with self._session_factory() as session:
            statement = (
                select(DocumentRecord)
                .order_by(DocumentRecord.created_at)
                .limit(limit)
                .offset(offset)
            )
            records = (await session.scalars(statement)).all()
            return [self._to_domain(record) for record in records]

    @staticmethod
    def _to_domain(record: DocumentRecord) -> Document:
        return Document(
            id=record.id,
            title=record.title,
            source_uri=record.source_uri,
            created_at=datetime.fromisoformat(record.created_at),
        )
