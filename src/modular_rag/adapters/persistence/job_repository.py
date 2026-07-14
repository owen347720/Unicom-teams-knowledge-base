"""SQLite repository for ingestion jobs."""

from typing import Any, cast

from sqlalchemy import update
from sqlalchemy.engine import CursorResult

from modular_rag.adapters.persistence.database import SessionFactory
from modular_rag.adapters.persistence.models import IngestionJobRecord
from modular_rag.domain.documents import IngestionStatus
from modular_rag.domain.errors import DomainError
from modular_rag.domain.jobs import IngestionJob


class SqliteJobRepository:
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    async def create(self, job: IngestionJob) -> None:
        async with self._session_factory() as session, session.begin():
            session.add(
                IngestionJobRecord(
                    id=job.id,
                    document_version_id=job.document_version_id,
                    status=job.status.value,
                    error_code=job.error_code,
                    error_message=job.error_message,
                    revision=job.revision,
                )
            )

    async def update_status(
        self,
        job_id: str,
        status: IngestionStatus,
        *,
        expected_revision: int,
    ) -> IngestionJob:
        async with self._session_factory() as session, session.begin():
            result = cast(
                CursorResult[Any],
                await session.execute(
                    update(IngestionJobRecord)
                    .where(
                        IngestionJobRecord.id == job_id,
                        IngestionJobRecord.revision == expected_revision,
                    )
                    .values(status=status.value, revision=expected_revision + 1)
                ),
            )
            if result.rowcount != 1:
                raise DomainError(
                    code="CONCURRENT_UPDATE",
                    safe_message="摄取任务已被其他操作更新",
                    details={"job_id": job_id},
                )
            record = await session.get(IngestionJobRecord, job_id)
            if record is None:  # pragma: no cover - guarded by rowcount
                raise AssertionError("updated ingestion job disappeared")
            return self._to_domain(record)

    @staticmethod
    def _to_domain(record: IngestionJobRecord) -> IngestionJob:
        return IngestionJob(
            id=record.id,
            document_version_id=record.document_version_id,
            status=IngestionStatus(record.status),
            revision=record.revision,
            error_code=record.error_code,
            error_message=record.error_message,
        )
