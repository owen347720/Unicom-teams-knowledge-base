from pathlib import Path

import pytest

from modular_rag.adapters.persistence.database import Database
from modular_rag.adapters.persistence.job_repository import SqliteJobRepository
from modular_rag.domain.documents import IngestionStatus
from modular_rag.domain.errors import DomainError
from modular_rag.domain.jobs import IngestionJob


@pytest.mark.asyncio
async def test_job_repository_rejects_stale_revision(tmp_path: Path) -> None:
    database = Database(tmp_path / "rag.sqlite3")
    await database.create_schema()
    repository = SqliteJobRepository(database.session_factory)
    job = IngestionJob(
        id="job_1",
        document_version_id="ver_1",
        status=IngestionStatus.PENDING,
        revision=0,
    )
    await repository.create(job)

    updated = await repository.update_status(
        "job_1",
        IngestionStatus.PARSING,
        expected_revision=0,
    )

    assert updated.revision == 1
    with pytest.raises(DomainError) as error:
        await repository.update_status(
            "job_1",
            IngestionStatus.FAILED,
            expected_revision=0,
        )
    await database.dispose()

    assert error.value.code == "CONCURRENT_UPDATE"
