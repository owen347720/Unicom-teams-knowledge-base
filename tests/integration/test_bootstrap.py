from pathlib import Path

import pytest

from modular_rag.bootstrap import build_container
from modular_rag.infrastructure.config.loader import load_settings


@pytest.mark.asyncio
async def test_bootstrap_builds_all_shared_services_from_configuration(tmp_path: Path) -> None:
    settings_path = tmp_path / "settings.yaml"
    data_dir = tmp_path / "data"
    settings_path.write_text(
        f"""
models:
  llm:
    provider: openai_compatible
    base_url: https://models.example/v1
    api_key: test-key
    model: answer-model
  embedding:
    provider: openai_compatible
    base_url: https://models.example/v1
    api_key: test-key
    model: embedding-model
storage:
  data_dir: {data_dir}
chunking:
  chunk_size: 800
  chunk_overlap: 100
  min_chunk_size: 80
retrieval:
  top_k: 8
  rrf_k: 60
  context_max_tokens: 3000
observability:
  trace_path: {data_dir / "traces" / "events.jsonl"}
mcp:
  allow_write_tools: false
evaluation:
  provider: custom
  thresholds:
    mrr: 0.6
""".strip(),
        encoding="utf-8",
    )

    container = await build_container(load_settings(settings_path))

    assert container.query is container.cli.query
    assert container.ingestion is container.cli.ingestion
    assert container.dashboard is not None
    assert (data_dir / "rag.sqlite3").exists()
    assert (data_dir / "chroma").is_dir()
    await container.close()
