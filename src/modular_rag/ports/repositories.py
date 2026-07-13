"""Persistence repository ports."""

from typing import Protocol, runtime_checkable

from modular_rag.domain.documents import Document


@runtime_checkable
class DocumentRepository(Protocol):
    async def save_document(self, document: Document) -> None: ...

    async def get_document(self, document_id: str) -> Document | None: ...

    async def list_documents(self, *, limit: int, offset: int) -> list[Document]: ...
