"""MCP tool registration isolated from transport startup."""

from pathlib import Path
from typing import Protocol

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations

from modular_rag.application.ingestion.commands import IngestCommand, IngestionResult
from modular_rag.application.query.pipeline import SearchResult
from modular_rag.domain.errors import DomainError
from modular_rag.domain.queries import QueryRequest, QueryResult
from modular_rag.interfaces.mcp.schemas import (
    EvidenceSchema,
    IngestionToolResult,
    OperationToolResult,
    QueryToolResult,
    SearchHitSchema,
    SearchToolResult,
)


class QueryUseCases(Protocol):
    async def query(self, request: QueryRequest) -> QueryResult: ...

    async def search_only(self, question: str, top_k: int = 8) -> SearchResult: ...


class IngestionUseCases(Protocol):
    async def ingest(self, command: IngestCommand) -> IngestionResult: ...

    async def delete(self, document_id: str) -> None: ...

    async def rebuild_indexes(self) -> None: ...


def register_tools(
    server: FastMCP,
    *,
    query_service: QueryUseCases,
    ingestion_service: IngestionUseCases | None,
    enable_write_tools: bool,
) -> None:
    read_only = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)

    @server.tool(annotations=read_only)
    async def query_knowledge_base(
        question: str, top_k: int = 8, include_evidence: bool = True
    ) -> QueryToolResult:
        """Answer a question using only evidence retrieved from the local knowledge base."""

        try:
            result = await query_service.query(
                QueryRequest(
                    question=question,
                    top_k=top_k,
                    include_evidence=include_evidence,
                )
            )
            return QueryToolResult(
                answer=result.answer,
                evidence=[
                    EvidenceSchema(
                        chunk_id=item.chunk_id,
                        document_id=item.document_id,
                        title=item.title,
                        page=item.page,
                        score=item.score,
                    )
                    for item in result.evidence
                ],
                trace_id=result.trace_id,
                degraded=result.degraded,
            )
        except DomainError as error:
            raise _tool_error(error) from error

    @server.tool(annotations=read_only)
    async def search_knowledge_base(question: str, top_k: int = 8) -> SearchToolResult:
        """Retrieve ranked evidence without generating an answer."""

        try:
            result = await query_service.search_only(question, top_k)
            return SearchToolResult(
                hits=[
                    SearchHitSchema(
                        chunk_id=item.chunk.id,
                        document_version_id=item.chunk.document_version_id,
                        text=item.chunk.text,
                        score=item.score,
                        metadata=dict(item.chunk.metadata),
                    )
                    for item in result.chunks
                ],
                degraded=result.degraded,
            )
        except DomainError as error:
            raise _tool_error(error) from error

    if not enable_write_tools or ingestion_service is None:
        return

    write = ToolAnnotations(
        readOnlyHint=False,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    )

    @server.tool(annotations=write)
    async def ingest_document(path: str, title: str | None = None) -> IngestionToolResult:
        """Ingest or update a local document. Disabled unless write tools are enabled."""

        try:
            result = await ingestion_service.ingest(IngestCommand(source=Path(path), title=title))
            return IngestionToolResult(
                document_id=result.document.id,
                version_id=result.version.id,
                status=result.version.status.value,
                chunk_count=len(result.chunks),
                idempotent=result.idempotent,
            )
        except DomainError as error:
            raise _tool_error(error) from error

    destructive = ToolAnnotations(
        readOnlyHint=False,
        destructiveHint=True,
        idempotentHint=True,
        openWorldHint=False,
    )

    @server.tool(annotations=destructive)
    async def delete_document(document_id: str) -> OperationToolResult:
        """Tombstone a document and remove its active derived indexes."""

        try:
            await ingestion_service.delete(document_id)
            return OperationToolResult(ok=True)
        except DomainError as error:
            raise _tool_error(error) from error


def _tool_error(error: DomainError) -> ToolError:
    return ToolError(f"{error.code}: {error.safe_message}")
