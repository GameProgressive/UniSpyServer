import sqlalchemy as sa
from sqlalchemy.orm import Session

from backends.library.database.protocols.electronic_arts import EaCrysis2Webdata


def query_store(db: Session, _COMMIT, params):
    return db.scalar(_COMMIT, params)


def select_crysis2_webdata(db: Session, params):
    return db.execute(
        sa.select(
            EaCrysis2Webdata.name,
            sa.case(
                (
                    EaCrysis2Webdata.name.in_(
                        [sa.bindparam("name"), sa.bindparam("alternative")]
                    ),
                    EaCrysis2Webdata.body,
                )
            ),
        )
        .select_from(EaCrysis2Webdata)
        .limit(sa.literal(65)),
        params,
    )
