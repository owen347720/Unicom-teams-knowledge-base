"""Official MCP SDK server configured exclusively for stdio transport."""

from mcp.server.fastmcp import FastMCP

from modular_rag.interfaces.mcp.tools import (
    IngestionUseCases,
    QueryUseCases,
    register_tools,
)


def create_mcp_server(
    *,
    query_service: QueryUseCases,
    ingestion_service: IngestionUseCases | None = None,
    enable_write_tools: bool = False,
) -> FastMCP:
    server = FastMCP(
        name="modular-rag",
        instructions=(
            "Search and query a local knowledge base. Answers include evidence and trace IDs."
        ),
        log_level="WARNING",
    )
    register_tools(
        server,
        query_service=query_service,
        ingestion_service=ingestion_service,
        enable_write_tools=enable_write_tools,
    )
    return server


def run_stdio(server: FastMCP) -> None:
    """Run MCP with stdout reserved for protocol frames."""

    server.run(transport="stdio")
