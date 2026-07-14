import sqlite3
from pathlib import Path

from modular_rag.application.operations.backup import create_backup, restore_backup


def test_sqlite_backup_and_restore_round_trip(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    database = data_dir / "rag.sqlite3"
    with sqlite3.connect(database) as connection:
        connection.execute("CREATE TABLE documents (id TEXT PRIMARY KEY, title TEXT NOT NULL)")
        connection.execute("INSERT INTO documents VALUES (?, ?)", ("doc_1", "Guide"))

    backup_dir = create_backup(data_dir, tmp_path / "backups")
    restored_dir = tmp_path / "restored"
    restore_backup(backup_dir, restored_dir)

    with sqlite3.connect(restored_dir / "rag.sqlite3") as connection:
        row = connection.execute("SELECT id, title FROM documents").fetchone()

    assert row == ("doc_1", "Guide")
    assert (backup_dir / "manifest.json").is_file()
    assert not (restored_dir / "chroma").exists()
