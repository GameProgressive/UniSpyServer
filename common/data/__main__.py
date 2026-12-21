"""Render service defaults for PostgreSQL or emit disposable test fixtures."""

import argparse
import sys
from pathlib import Path

import activision
import gamespy
import team17

SERVICES = (gamespy, activision, team17)
DATABASE = Path(__file__).resolve().parent.parent / "database"
MARKER = "-- Generated service data from common/data/"


def write_defaults() -> None:
    for service in SERVICES:
        name = service.__name__
        path = DATABASE / f"{name}.sql"
        schema, marker, _ = path.read_text(encoding="utf-8").partition(MARKER)
        if not marker:
            raise ValueError(f"Missing service data marker in {path}")
        path.write_text(
            f"{schema}{MARKER}{name}.py\n{service.DEFAULT_SQL.strip()}\n",
            encoding="utf-8",
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write-defaults", action="store_true")
    mode.add_argument("--test-data", action="store_true")
    args = parser.parse_args()
    if args.write_defaults:
        write_defaults()
        return
    sql = "\n\n".join(service.TEST_SQL.strip() for service in SERVICES)
    sys.stdout.buffer.write(f"\\set ON_ERROR_STOP on\nBEGIN;\n{sql}\nCOMMIT;\n".encode())


if __name__ == "__main__":
    main()
