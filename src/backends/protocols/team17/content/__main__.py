import argparse
from pathlib import Path

from sqlalchemy.orm import Session

from .handlers import _MAX_CATALOG, publish_catalog

if __name__ == "__main__":
    from backends.library.database.engine import get_engine

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("--replace", action="store_true", help="Update matching rows")
    options = parser.parse_args()
    with options.catalog.open("rb") as stream, Session(get_engine()) as db, db.begin():
        publish_catalog(db, stream.read(_MAX_CATALOG + 1), replace=options.replace)
