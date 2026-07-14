from pathlib import Path

import pytest

from modular_rag.infrastructure.config.loader import (
    ConfigurationError,
    load_settings,
    settings_fingerprint,
)


def _write_settings(path: Path) -> None:
    path.write_text(
        """
models:
  llm:
    provider: openai_compatible
    base_url: https://yaml.example/v1
    api_key: yaml-secret
    model: model-from-yaml
""".strip(),
        encoding="utf-8",
    )


def test_environment_overrides_yaml(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "settings.yaml"
    _write_settings(config_path)
    monkeypatch.setenv("RAG_LLM_MODEL", "model-from-env")

    settings = load_settings(config_path)

    assert settings.models.llm.model == "model-from-env"


def test_cli_overrides_environment_and_yaml(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "settings.yaml"
    _write_settings(config_path)
    monkeypatch.setenv("RAG_LLM_MODEL", "model-from-env")

    settings = load_settings(
        config_path,
        cli_overrides={"models.llm.model": "model-from-cli"},
    )

    assert settings.models.llm.model == "model-from-cli"


def test_environment_reference_is_resolved(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "settings.yaml"
    _write_settings(config_path)
    config_path.write_text(
        config_path.read_text(encoding="utf-8").replace("yaml-secret", "${RAG_LLM_API_KEY}"),
        encoding="utf-8",
    )
    monkeypatch.setenv("RAG_LLM_API_KEY", "secret-from-env")

    settings = load_settings(config_path)

    assert settings.models.llm.api_key.get_secret_value() == "secret-from-env"


def test_missing_environment_reference_has_clear_error(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "settings.yaml"
    _write_settings(config_path)
    config_path.write_text(
        config_path.read_text(encoding="utf-8").replace("yaml-secret", "${MISSING_SECRET}"),
        encoding="utf-8",
    )
    monkeypatch.delenv("MISSING_SECRET", raising=False)

    with pytest.raises(ConfigurationError, match="MISSING_SECRET"):
        load_settings(config_path)


def test_secret_is_excluded_from_repr_and_fingerprint(tmp_path: Path) -> None:
    config_path = tmp_path / "settings.yaml"
    _write_settings(config_path)

    settings = load_settings(config_path)
    fingerprint = settings_fingerprint(settings)

    assert "yaml-secret" not in repr(settings)
    assert "yaml-secret" not in fingerprint
    assert len(fingerprint) == 64


def test_invalid_settings_are_reported_as_configuration_error(tmp_path: Path) -> None:
    config_path = tmp_path / "settings.yaml"
    _write_settings(config_path)
    config_path.write_text(
        config_path.read_text(encoding="utf-8").replace("    model: model-from-yaml", ""),
        encoding="utf-8",
    )

    with pytest.raises(ConfigurationError, match=r"models\.llm\.model"):
        load_settings(config_path)


def test_evaluation_thresholds_are_config_driven(tmp_path: Path) -> None:
    config_path = tmp_path / "settings.yaml"
    _write_settings(config_path)
    config_path.write_text(
        config_path.read_text(encoding="utf-8")
        + "\nevaluation:\n  provider: custom\n  thresholds:\n    mrr: 0.75\n",
        encoding="utf-8",
    )

    settings = load_settings(config_path)

    assert settings.evaluation.provider == "custom"
    assert settings.evaluation.thresholds == {"mrr": 0.75}
