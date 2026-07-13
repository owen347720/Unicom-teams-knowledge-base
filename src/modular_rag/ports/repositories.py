"""Persistence repository ports."""

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from modular_rag.domain.chunks import Chunk
from modular_rag.domain.documents import Document, DocumentVersion, IngestionStatus


@runtime_checkable
class DocumentRepository(Protocol):
    async def save_document(self, document: Document) -> None: ...

    async def get_document(self, document_id: str) -> Document | None: ...

    async def list_documents(self, *, limit: int, offset: int) -> list[Document]: ...


@runtime_checkable
class IngestionRepository(Protocol):
    async def save_version(self, version: DocumentVersion) -> None: ...

    async def find_version(
        self, document_id: str, content_hash: str, pipeline_version: str
    ) -> DocumentVersion | None: ...

    async def find_version_for_source(
        self, source_uri: str, *, pipeline_version: str
    ) -> DocumentVersion | None: ...

    async def set_status(
        self, version_id: str, status: IngestionStatus
    ) -> DocumentVersion: ...

    async def save_chunks(self, version_id: str, chunks: Sequence[Chunk]) -> None: ...

    async def get_chunks(self, version_id: str) -> list[Chunk]: ...

    async def list_active_chunks(self) -> list[Chunk]: ...

    async def activate_version(self, version_id: str) -> DocumentVersion: ...

    async def get_active_version(self, document_id: str) -> DocumentVersion | None: ...

    async def tombstone_document(self, document_id: str) -> list[str]: ...
