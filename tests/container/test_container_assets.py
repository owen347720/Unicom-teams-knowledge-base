from pathlib import Path

import yaml

ROOT = Path(__file__).parents[2]


def test_dockerfile_is_reproducible_and_runs_as_non_root() -> None:
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")

    assert dockerfile.count("FROM ") >= 3
    assert "python:3.12" in dockerfile
    assert "uv sync --locked --no-dev --no-editable" in dockerfile
    assert "USER app" in dockerfile
    assert "API_KEY" not in dockerfile
    assert 'CMD ["modular-rag-mcp"]' in dockerfile


def test_compose_has_isolated_mcp_and_dashboard_profiles() -> None:
    compose = yaml.safe_load((ROOT / "compose.yaml").read_text(encoding="utf-8"))
    services = compose["services"]

    assert services["mcp"]["profiles"] == ["mcp"]
    assert services["mcp"]["stdin_open"] is True
    assert "ports" not in services["mcp"]
    assert services["dashboard"]["profiles"] == ["dashboard"]
    assert services["dashboard"]["healthcheck"]["test"]
    assert services["dashboard"]["read_only"] is True
    assert services["dashboard"]["cap_drop"] == ["ALL"]
    assert any("rag-data:/app/data" in volume for volume in services["dashboard"]["volumes"])
    assert "rag-data" in compose["volumes"]


def test_docker_context_excludes_secrets_and_runtime_data() -> None:
    patterns = (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()

    assert ".env" in patterns
    assert ".git" in patterns
    assert ".venv" in patterns
    assert "data" in patterns
    assert "settings.yaml" in patterns


def test_deployment_guide_documents_stdio_and_persistence_commands() -> None:
    guide = (ROOT / "docs/guides/deployment.md").read_text(encoding="utf-8")

    assert "docker compose run --rm -T mcp" in guide
    assert "docker compose --profile dashboard up -d" in guide
    assert "rag-data" in guide
    assert "SSH" in guide
