from pathlib import Path
from stat import S_IXUSR

ROOT = Path(__file__).parents[2]


def test_release_verification_script_is_executable_and_complete() -> None:
    script = ROOT / "scripts/verify_release.sh"
    content = script.read_text(encoding="utf-8")

    assert script.stat().st_mode & S_IXUSR
    assert "ruff format --check" in content
    assert "mypy" in content
    assert "pytest" in content
    assert "pip-audit" in content
    assert "docker compose" in content


def test_release_documentation_records_security_and_known_limits() -> None:
    security = (ROOT / "docs/guides/security.md").read_text(encoding="utf-8")
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")

    assert "威胁模型" in security
    assert "stdio" in security
    assert "allow_write_tools" in security
    assert "已知限制" in security
    assert "1.0.0-rc.1" in changelog


def test_benchmark_command_and_backup_drill_are_documented() -> None:
    operations = (ROOT / "docs/guides/operations.md").read_text(encoding="utf-8")
    benchmark_script = ROOT / "scripts/benchmark.py"

    assert benchmark_script.is_file()
    assert "scripts/benchmark.py" in operations
    assert "create_backup" in operations
    assert "restore_backup" in operations
    assert (ROOT / "scripts/smoke_mcp.py").is_file()
