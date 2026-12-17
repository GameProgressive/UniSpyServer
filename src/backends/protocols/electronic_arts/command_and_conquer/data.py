import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.protocols.electronic_arts import (
    EaCncContent,
    EaCncLadderReports,
)


def insert_cnc_ladder_reports(db: Session, params):
    return db.execute(
        pg.insert(EaCncLadderReports)
        .values(
            {
                "gamename": sa.bindparam("game"),
                "source_ip": sa.cast(sa.bindparam("ip"), pg.INET),
                "body": sa.bindparam("body"),
            }
        )
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_cnc_content(db: Session, params):
    return db.execute(
        sa.select(EaCncContent.body, EaCncContent.last_modified)
        .select_from(EaCncContent)
        .where(EaCncContent.path == sa.bindparam("path")),
        params,
    )
