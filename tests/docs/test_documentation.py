from pathlib import Path

from modular_rag.application.ingestion.pipeline import IngestionPipeline
from modular_rag.application.query.pipeline import QueryPipeline
from modular_rag.interfaces.mcp.server import create_mcp_server

ROOT = Path(__file__).parents[2]


def test_learning_documentation_covers_core_architecture_and_operations() -> None:
    required = [
        "docs/architecture/overview.md",
        "docs/architecture/data-flow.md",
        "docs/guides/getting-started.md",
        "docs/guides/configuration.md",
        "docs/guides/operations.md",
        "docs/modules/query-pipeline.md",
        "docs/modules/ingestion-pipeline.md",
        "docs/modules/mcp-server.md",
        "docs/modules/evaluation-management.md",
    ]

    assert all((ROOT / path).is_file() for path in required)


def test_documented_public_symbols_exist_and_readme_has_runnable_commands() -> None:
    assert QueryPipeline.__name__ == "QueryPipeline"
    assert IngestionPipeline.__name__ == "IngestionPipeline"
    assert callable(create_mcp_server)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "modular-rag config-check" in readme
    assert "modular-rag-mcp" in readme
    assert "streamlit run" in readme
