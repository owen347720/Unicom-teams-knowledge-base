from datetime import UTC, datetime

import pytest

from fakes.repositories import FakeDocumentRepository
from modular_rag.domain.documents import Document
from modular_rag.ports.repositories import DocumentRepository


@pytest.mark.asyncio
async def test_fake_document_repository_matches_port() -> None:
    repository = FakeDocumentRepository()
    document = Document(
        id="doc_1",
        title="Guide",
        source_uri="file:///guide.pdf",
        created_at=datetime.now(UTC),
    )

    await repository.save_document(document)

    assert isinstance(repository, DocumentRepository)
    assert await repository.get_document("doc_1") == document
    assert await repository.list_documents(limit=10, offset=0) == [document]
