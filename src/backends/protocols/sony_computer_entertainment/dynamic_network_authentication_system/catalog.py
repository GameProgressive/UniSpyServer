"""Validate and import one operator DNAS response catalog in a transaction."""

import argparse
from pathlib import Path

from sqlalchemy.orm import Session

from core.contracts.publication import DnasCatalog

from . import data as storage


def load(db: Session, root: Path) -> int:
    with root.open("rb") as f:
        catalog = DnasCatalog.model_validate_json(f.read(96 * 1024**2 + 1))
    error = catalog.error
    entries = [item.model_dump() for item in catalog.entries]
    if len(error) + sum(
        len(item.body) for item in catalog.entries
    ) > 64 * 1024**2 or any(
        item.endpoint == "connect" and len(item.body) < 0x148
        for item in catalog.entries
    ):
        raise ValueError("Invalid publication size")
    storage.insert_dnas_error_response(db, {"value": error})
    if entries:
        storage.insert_dnas_responses(db, entries)
    return len(entries)


if __name__ == "__main__":
    from backends.library.database.engine import get_engine

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    with Session(get_engine()) as db, db.begin():
        count = load(db, args.root)
    print(f"Imported {count} DNAS entries")
