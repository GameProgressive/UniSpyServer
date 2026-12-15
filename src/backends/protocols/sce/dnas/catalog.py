"""Validate and import one operator DNAS response catalog in a transaction."""

import argparse
import re
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session


def _read(path: Path, minimum: int = 1) -> bytes:
    if not path.is_file() or path.is_symlink():
        raise ValueError(f"Expected a file: {path}")
    with path.open("rb") as source:
        value = source.read(1024**2 + 1)
    if not minimum <= len(value) <= 1024**2:
        raise ValueError(f"Unexpected response length: {path}")
    return value


def load(db: Session, root: Path) -> int:
    error = _read(root / "error-response.bin")
    total = len(error)
    entries = []
    for region in ("eu", "us", "gai"):
        for endpoint in ("others", "connect"):
            directory = root / region / endpoint
            if directory.is_symlink() or directory.parent.is_symlink():
                raise ValueError("Symlink in catalog")
            if not directory.exists():
                continue
            for file in directory.iterdir():
                match = re.fullmatch(r"([0-9a-f]{16})_([0-9a-f]{8})\.bin", file.name)
                if not match:
                    raise ValueError(f"Unexpected catalog entry: {file}")
                body = _read(file, 0x148 if endpoint == "connect" else 1)
                total += len(body)
                if len(entries) >= 4096 or total > 64 * 1024**2:
                    raise ValueError("Catalog too large")
                entries.append(
                    {
                        "region": region,
                        "endpoint": endpoint,
                        "title": bytes.fromhex(match[1]),
                        "kind": bytes.fromhex(match[2]),
                        "body": body,
                    }
                )
    db.execute(
        text("""
        INSERT INTO sce.dnas_error_response VALUES(true,:value)
        ON CONFLICT(singleton) DO UPDATE SET body=excluded.body
    """),
        {"value": error},
    )
    if entries:
        db.execute(
            text("""
            INSERT INTO sce.dnas_responses VALUES(:region,:endpoint,:title,:kind,:body)
            ON CONFLICT(region,endpoint,title_auth_id,request_kind) DO UPDATE SET body=excluded.body
        """),
            entries,
        )
    return len(entries)


if __name__ == "__main__":
    from backends.library.database.engine import get_engine

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    with Session(get_engine()) as db, db.begin():
        count = load(db, args.root)
    print(f"Imported {count} DNAS entries")
