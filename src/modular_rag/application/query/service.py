"""Stable query use-case facade for CLI, MCP, and Dashboard interfaces."""

from modular_rag.application.query.pipeline import QueryPipeline, SearchResult
from modular_rag.domain.queries import QueryRequest, QueryResult


class QueryService:
    def __init__(self, pipeline: QueryPipeline) -> None:
        self._pipeline = pipeline

    async def query(self, request: QueryRequest) -> QueryResult:
        return await self._pipeline.query(request)

    async def search_only(self, question: str, top_k: int = 8) -> SearchResult:
        return await self._pipeline.search_only(question, top_k)
