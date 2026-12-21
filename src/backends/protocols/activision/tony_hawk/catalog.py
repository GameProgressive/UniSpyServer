"""Validate and replace a Tony Hawk catalogue without deleting user uploads."""

import argparse
from pathlib import Path

from sqlalchemy.orm import Session

from core.contracts.publication import HawkCatalog

from . import data as storage


def publish_catalog(db: Session, path: Path) -> None:
    with path.open("rb") as f:
        catalog = HawkCatalog.model_validate_json(f.read(32 * 1024**2 + 1))
    if sum(len(a.body) for a in catalog.assets) > 16 * 1024**2:
        raise ValueError("Publication too large")
    for a in catalog.assets:
        if not a.host or len(a.host) > 255 or not a.path or len(a.path) > 256:
            raise ValueError("Invalid asset identifier")
        if len(a.body) > (32768 if a.category == "portrait" else 99999):
            raise ValueError("Asset exceeds storage limit")
    with db.begin_nested():
        storage.update_th_publication_settings(
            db, catalog.model_dump(exclude={"assets", "vaults"})
        )
        storage.delete_th_vaults(db)
        storage.delete_th_assets(db)
        if catalog.vaults:
            storage.insert_th_vaults(db, [v.model_dump() for v in catalog.vaults])
        if catalog.assets:
            storage.insert_th_assets(
                db, [a.model_dump(exclude={"category"}) for a in catalog.assets]
            )


if __name__ == "__main__":
    from backends.library.database.engine import get_engine

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path)
    options = parser.parse_args()
    with Session(get_engine()) as db, db.begin():
        publish_catalog(db, options.catalog)
