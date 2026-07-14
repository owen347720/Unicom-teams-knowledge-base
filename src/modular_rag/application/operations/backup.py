"""Consistent SQLite backup and guarded restore operations."""

import json
import shutil
import sqlite3
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from uuid import uuid4


def create_backup(data_dir: Path, destination_root: Path) -> Path:
    """Create a transactionally consistent SQLite backup with an integrity manifest."""

    source_path = data_dir / "rag.sqlite3"
    if not source_path.is_file():
        raise FileNotFoundError(f"SQLite database not found: {source_path}")
    destination_root.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S.%fZ")
    final_dir = destination_root / f"backup-{timestamp}"
    temporary_dir = destination_root / f".backup-{uuid4().hex}.tmp"
    temporary_dir.mkdir()
    backup_path = temporary_dir / "rag.sqlite3"
    try:
        with (
            sqlite3.connect(f"file:{source_path}?mode=ro", uri=True) as source,
            sqlite3.connect(backup_path) as destination,
        ):
            source.backup(destination)
        manifest = {
            "created_at": datetime.now(UTC).isoformat(),
            "database": "rag.sqlite3",
            "sha256": _file_hash(backup_path),
            "derived_indexes_included": False,
        }
        (temporary_dir / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        temporary_dir.replace(final_dir)
    except Exception:
        shutil.rmtree(temporary_dir, ignore_errors=True)
        raise
    return final_dir


def restore_backup(backup_dir: Path, target_data_dir: Path) -> Path:
    """Restore a verified backup into a new or empty data directory."""

    if target_data_dir.exists() and any(target_data_dir.iterdir()):
        raise FileExistsError(f"restore target must be empty: {target_data_dir}")
    manifest_path = backup_dir / "manifest.json"
    source_path = backup_dir / "rag.sqlite3"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("sha256") != _file_hash(source_path):
        raise ValueError("backup integrity check failed")
    target_data_dir.mkdir(parents=True, exist_ok=True)
    restored_path = target_data_dir / "rag.sqlite3"
    shutil.copy2(source_path, restored_path)
    return restored_path


def _file_hash(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
