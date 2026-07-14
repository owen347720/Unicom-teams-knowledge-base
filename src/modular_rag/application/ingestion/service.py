"""Facade shared by ingestion interfaces."""

from modular_rag.application.ingestion.commands import IngestCommand, IngestionResult
from modular_rag.application.ingestion.pipeline import IngestionPipeline


class IngestionService:
    def __init__(self, pipeline: IngestionPipeline) -> None:
        self._pipeline = pipeline

    async def ingest(self, command: IngestCommand) -> IngestionResult:
        return await self._pipeline.ingest(command)

    async def retry(self, command: IngestCommand) -> IngestionResult:
        return await self._pipeline.ingest(command)

    async def delete(self, document_id: str) -> None:
        await self._pipeline.delete(document_id)

    async def rebuild_indexes(self) -> None:
        await self._pipeline.rebuild_indexes()
