from datetime import UTC, datetime
from pathlib import Path

import pytest

from modular_rag.adapters.persistence.database import Database
from modular_rag.adapters.persistence.document_repository import SqliteDocumentRepository
from modular_rag.domain.documents import Document


@pytest.mark.asyncio
async def test_document_repository_persists_across_connections(tmp_path: Path) -> None:
    database_path = tmp_path / "rag.sqlite3"
    database = Database(database_path)
    await database.create_schema()
    repository = SqliteDocumentRepository(database.session_factory)
    document = Document(
        id="doc_1",
        title="Guide",
        source_uri="file:///guide.pdf",
        created_at=datetime.now(UTC),
    )

    await repository.save_document(document)
    await database.dispose()

    reopened = Database(database_path)
    repository = SqliteDocumentRepository(reopened.session_factory)
    loaded = await repository.get_document("doc_1")
    documents = await repository.list_documents(limit=10, offset=0)
    await reopened.dispose()

    assert loaded == document
    assert documents == [document]


@pytest.mark.asyncio
async def test_database_enables_sqlite_safety_pragmas(tmp_path: Path) -> None:
    database = Database(tmp_path / "rag.sqlite3")

    async with database.engine.connect() as connection:
        journal_mode = (await connection.exec_driver_sql("PRAGMA journal_mode")).scalar_one()
        foreign_keys = (await connection.exec_driver_sql("PRAGMA foreign_keys")).scalar_one()
        busy_timeout = (await connection.exec_driver_sql("PRAGMA busy_timeout")).scalar_one()
    await database.dispose()

    assert journal_mode == "wal"
    assert foreign_keys == 1
    assert busy_timeout == 5000
