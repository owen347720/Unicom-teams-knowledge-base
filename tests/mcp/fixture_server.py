"""Subprocess fixture proving that stdout remains an MCP-only channel."""

from modular_rag.application.query.pipeline import SearchResult
from modular_rag.domain.queries import Evidence, QueryRequest, QueryResult
from modular_rag.interfaces.mcp.server import create_mcp_server, run_stdio


class FixtureQueryService:
    async def query(self, request: QueryRequest) -> QueryResult:
        return QueryResult(
            answer=f"fixture {request.question} [S1]",
            evidence=(Evidence("c1", "d1", "Fixture", 1, 1.0),),
            trace_id="tr_fixture",
        )

    async def search_only(self, question: str, top_k: int = 8) -> SearchResult:
        del question, top_k
        return SearchResult(chunks=(), degraded=False)


if __name__ == "__main__":
    run_stdio(create_mcp_server(query_service=FixtureQueryService()))
