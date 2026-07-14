"""Lazy production services for one-shot CLI commands."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from modular_rag.application.ingestion.commands import IngestCommand, IngestionResult
from modular_rag.application.query.pipeline import SearchResult
from modular_rag.bootstrap import ApplicationContainer, build_container
from modular_rag.domain.documents import Document
from modular_rag.domain.queries import QueryRequest, QueryResult
from modular_rag.infrastructure.config.loader import load_settings, settings_fingerprint


@dataclass(slots=True)
class RuntimeCliServices:
    """Build expensive adapters only when the selected command needs them."""

    settings_path: Path
    _container: ApplicationContainer | None = field(default=None, init=False)

    def check_config(self, path: Path) -> Mapping[str, object]:
        return {"valid": True, "fingerprint": settings_fingerprint(load_settings(path))}

    async def query(self, request: QueryRequest) -> QueryResult:
        return await (await self._get_container()).query.query(request)

    async def search_only(self, question: str, top_k: int = 8) -> SearchResult:
        return await (await self._get_container()).query.search_only(question, top_k)

    async def ingest(self, command: IngestCommand) -> IngestionResult:
        return await (await self._get_container()).ingestion.ingest(command)

    async def delete(self, document_id: str) -> None:
        await (await self._get_container()).ingestion.delete(document_id)

    async def rebuild_indexes(self) -> None:
        await (await self._get_container()).ingestion.rebuild_indexes()

    async def list_documents(self, *, limit: int, offset: int) -> list[Document]:
        return await (await self._get_container()).cli.documents.list_documents(
            limit=limit, offset=offset
        )

    async def evaluate_path(self, dataset: Path) -> Mapping[str, object]:
        return await (await self._get_container()).evaluation.evaluate_path(dataset)

    async def close(self) -> None:
        if self._container is not None:
            await self._container.close()

    async def _get_container(self) -> ApplicationContainer:
        if self._container is None:
            self._container = await build_container(load_settings(self.settings_path))
        return self._container
