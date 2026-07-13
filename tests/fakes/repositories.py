"""In-memory repository fakes."""

from modular_rag.domain.documents import Document


class FakeDocumentRepository:
    def __init__(self) -> None:
        self._documents: dict[str, Document] = {}

    async def save_document(self, document: Document) -> None:
        self._documents[document.id] = document

    async def get_document(self, document_id: str) -> Document | None:
        return self._documents.get(document_id)

    async def list_documents(self, *, limit: int, offset: int) -> list[Document]:
        return list(self._documents.values())[offset : offset + limit]
