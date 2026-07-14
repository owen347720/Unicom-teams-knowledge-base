"""Process entry points for stdio MCP and other long-running interfaces."""

import asyncio
from os import getenv
from pathlib import Path

from modular_rag.bootstrap import build_container
from modular_rag.infrastructure.config.loader import load_settings
from modular_rag.interfaces.mcp.server import create_mcp_server, run_stdio


def mcp_main() -> None:
    """Start the MCP server with stdout reserved for stdio protocol frames."""

    settings_path = Path(getenv("RAG_SETTINGS_PATH", "settings.yaml"))
    settings = load_settings(settings_path)
    container = asyncio.run(build_container(settings))
    server = create_mcp_server(
        query_service=container.query,
        ingestion_service=container.ingestion,
        enable_write_tools=settings.mcp.allow_write_tools,
    )
    try:
        run_stdio(server)
    finally:
        asyncio.run(container.close())
