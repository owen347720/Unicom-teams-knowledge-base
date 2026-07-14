#!/usr/bin/env sh
set -eu

cd "$(dirname "$0")/.."

uv run ruff format --check src tests scripts
uv run ruff check src tests scripts
uv run mypy src
uv run pytest -m "not external" --cov=modular_rag --cov-fail-under=85
uv run pip-audit
uv run python scripts/benchmark.py --iterations 100 --candidates 100

if [ "${VERIFY_CONTAINERS:-0}" = "1" ]; then
  docker compose --env-file .env.example --profile mcp --profile dashboard config >/dev/null
  docker compose --env-file .env.example --profile dashboard build dashboard
  uv run python scripts/smoke_mcp.py
fi
