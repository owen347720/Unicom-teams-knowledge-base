#!/usr/bin/env python3
"""Handshake with the release image over a real Docker stdio transport."""

import asyncio
import json
import sys
from pathlib import Path

from mcp.client.stdio import stdio_client

from mcp import ClientSession, StdioServerParameters


async def smoke() -> None:
    root = Path(__file__).parents[1]
    settings = root / "settings.example.yaml"
    parameters = StdioServerParameters(
        command="docker",
        args=[
            "run",
            "--rm",
            "-i",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,size=256m",
            "--mount",
            "type=volume,source=modular-rag-mcp-smoke,target=/app/data",
            "--mount",
            f"type=bind,source={settings},target=/app/settings.yaml,readonly",
            "-e",
            "RAG_SETTINGS_PATH=/app/settings.yaml",
            "-e",
            "RAG_LLM_BASE_URL=https://model-host.example/v1",
            "-e",
            "RAG_LLM_API_KEY=replace-me",
            "-e",
            "RAG_LLM_MODEL=replace-me",
            "-e",
            "RAG_EMBEDDING_BASE_URL=https://model-host.example/v1",
            "-e",
            "RAG_EMBEDDING_API_KEY=replace-me",
            "-e",
            "RAG_EMBEDDING_MODEL=replace-me",
            "modular-rag:0.1.0",
            "modular-rag-mcp",
        ],
    )
    async with (
        stdio_client(parameters, errlog=sys.stderr) as (read, write),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        tools = await session.list_tools()
    print(json.dumps({"tools": sorted(tool.name for tool in tools.tools)}))


if __name__ == "__main__":
    asyncio.run(smoke())
