import sys
from pathlib import Path

import pytest

from modular_rag.interfaces.cli.app import main


def test_config_check_does_not_initialize_runtime_services(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    settings_path = tmp_path / "settings.yaml"
    settings_path.write_text(
        """
models:
  llm:
    provider: openai_compatible
    base_url: https://models.example/v1
    api_key: test-key
    model: answer-model
""".strip(),
        encoding="utf-8",
    )

    async def fail_if_built(settings):
        raise AssertionError("config-check must not build runtime services")

    monkeypatch.setattr("modular_rag.bootstrap.build_container", fail_if_built)
    monkeypatch.setattr(
        sys,
        "argv",
        ["modular-rag", "config-check", "--path", str(settings_path), "--json"],
    )

    with pytest.raises(SystemExit) as exit_info:
        main()

    assert exit_info.value.code == 0
    assert '"valid": true' in capsys.readouterr().out
