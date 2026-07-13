"""Load application settings from YAML and environment variables."""

import os
import re
from collections.abc import Mapping
from copy import deepcopy
from hashlib import sha256
from json import dumps
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from modular_rag.infrastructure.config.schema import AppSettings

_ENV_REFERENCE = re.compile(r"^\$\{([A-Z][A-Z0-9_]*)\}$")


class ConfigurationError(ValueError):
    """Raised when configuration cannot be resolved or validated."""


def load_settings(
    path: Path,
    *,
    cli_overrides: Mapping[str, object] | None = None,
) -> AppSettings:
    """Load settings with environment variables taking precedence over YAML."""

    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    data: dict[str, Any] = resolve_env_refs(deepcopy(raw))

    if model := os.getenv("RAG_LLM_MODEL"):
        data["models"]["llm"]["model"] = model

    for dotted_path, value in (cli_overrides or {}).items():
        _set_nested(data, dotted_path, value)

    try:
        return AppSettings.model_validate(data)
    except ValidationError as error:
        locations = ", ".join(".".join(map(str, item["loc"])) for item in error.errors())
        raise ConfigurationError(f"Invalid configuration at: {locations}") from error


def _set_nested(data: dict[str, Any], dotted_path: str, value: object) -> None:
    keys = dotted_path.split(".")
    target = data
    for key in keys[:-1]:
        target = target.setdefault(key, {})
    target[keys[-1]] = value


def resolve_env_refs(value: Any) -> Any:
    """Recursively replace exact ``${ENV_VAR}`` references."""

    if isinstance(value, dict):
        return {key: resolve_env_refs(item) for key, item in value.items()}
    if isinstance(value, list):
        return [resolve_env_refs(item) for item in value]
    if isinstance(value, str) and (match := _ENV_REFERENCE.fullmatch(value)):
        variable_name = match.group(1)
        try:
            return os.environ[variable_name]
        except KeyError as error:
            raise ConfigurationError(
                f"Required environment variable is not set: {variable_name}"
            ) from error
    return value


def settings_fingerprint(settings: AppSettings) -> str:
    """Return a deterministic SHA-256 fingerprint with secrets masked."""

    serialized = dumps(
        settings.model_dump(mode="json"),
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    )
    return sha256(serialized.encode("utf-8")).hexdigest()
