#!/usr/bin/env python3
"""Create or restore an integrity-checked SQLite backup."""

import argparse
from pathlib import Path

from modular_rag.application.operations.backup import create_backup, restore_backup


def main() -> None:
    parser = argparse.ArgumentParser()
    subcommands = parser.add_subparsers(dest="command", required=True)
    create = subcommands.add_parser("create")
    create.add_argument("data_dir", type=Path)
    create.add_argument("destination_root", type=Path)
    restore = subcommands.add_parser("restore")
    restore.add_argument("backup_dir", type=Path)
    restore.add_argument("target_data_dir", type=Path)
    arguments = parser.parse_args()
    if arguments.command == "create":
        output = create_backup(arguments.data_dir, arguments.destination_root)
    else:
        output = restore_backup(arguments.backup_dir, arguments.target_data_dir)
    print(output)


if __name__ == "__main__":
    main()
