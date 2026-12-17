import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.protocols.nintendo_wifi_connection import DwcGtsProfiles


def insert_gts_profiles(db: Session, params):
    incoming = pg.insert(DwcGtsProfiles).values(
        {
            "generation": sa.bindparam("g"),
            "pid": sa.bindparam("pid"),
            "body": sa.bindparam("body"),
            "updated_at": sa.bindparam("now"),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["generation", "pid"],
            set_={
                "body": sa.func.coalesce(incoming.excluded.body, DwcGtsProfiles.body),
                "updated_at": sa.bindparam("now"),
            },
        ).execution_options(dml_strategy="orm"),
        params,
    )
