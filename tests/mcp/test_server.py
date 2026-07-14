import sys
import tempfile
from pathlib import Path

import pytest
from mcp.client.stdio import stdio_client
from mcp.shared.memory import create_connected_server_and_client_session

from mcp import ClientSession, StdioServerParameters
from modular_rag.application.query.pipeline import SearchResult
from modular_rag.domain.chunks import Chunk, ScoredChunk
from modular_rag.domain.queries import Evidence, QueryRequest, QueryResult
from modular_rag.interfaces.mcp.server import create_mcp_server


class StubQueryService:
    async def query(self, request: QueryRequest) -> QueryResult:
        return QueryResult(
            answer=f"answer: {request.question} [S1]",
            evidence=(Evidence("c1", "d1", "Guide", 1, 0.9),),
            trace_id="tr_test",
        )

    async def search_only(self, question: str, top_k: int = 8) -> SearchResult:
        del question, top_k
        return SearchResult(
            chunks=(
                ScoredChunk(
                    chunk=Chunk("c1", "v1", "evidence", "evidence", 0),
                    score=0.9,
                ),
            ),
            degraded=False,
        )


@pytest.mark.asyncio
async def test_read_tools_are_structured_and_write_tools_default_off() -> None:
    server = create_mcp_server(query_service=StubQueryService())
    async with create_connected_server_and_client_session(
        server, raise_exceptions=True
    ) as client_session:
        tools = await client_session.list_tools()
        result = await client_session.call_tool(
            "query_knowledge_base", {"question": "hello", "top_k": 3}
        )

    assert {tool.name for tool in tools.tools} == {
        "query_knowledge_base",
        "search_knowledge_base",
    }
    assert not result.isError
    assert result.structuredContent is not None
    assert result.structuredContent["answer"] == "answer: hello [S1]"
    assert result.structuredContent["trace_id"] == "tr_test"


@pytest.mark.asyncio
async def test_stdio_subprocess_completes_handshake_without_stdout_pollution() -> None:
    fixture = Path(__file__).with_name("fixture_server.py")
    parameters = StdioServerParameters(command=sys.executable, args=[str(fixture)])

    with tempfile.TemporaryFile(mode="w+") as stderr:
        async with (
            stdio_client(parameters, errlog=stderr) as (read, write),
            ClientSession(read, write) as session,
        ):
            await session.initialize()
            tools = await session.list_tools()
            result = await session.call_tool(
                "query_knowledge_base", {"question": "stdio", "top_k": 1}
            )

    assert {tool.name for tool in tools.tools} == {
        "query_knowledge_base",
        "search_knowledge_base",
    }
    assert not result.isError
