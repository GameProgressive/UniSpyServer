import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.protocols.nintendo_wifi_connection import (
    DwcPkmnPlazaProfiles,
    DwcPkmnPlazaRuntime,
    DwcPkmnPlazaSubmissions,
)


def insert_pkmn_plaza_runtime(db: Session, params):
    incoming = pg.insert(DwcPkmnPlazaRuntime).values(
        {
            "schedule": sa.bindparam("schedule"),
            "vip": sa.bindparam("vip"),
            "questionnaire": sa.bindparam("questionnaire"),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["singleton"],
            set_={
                "schedule": incoming.excluded.schedule,
                "vip": incoming.excluded.vip,
                "questionnaire": incoming.excluded.questionnaire,
            },
        ).execution_options(dml_strategy="orm"),
        params,
    )


def update_pkmn_plaza_runtime(db: Session, params):
    return db.scalar(
        sa.update(DwcPkmnPlazaRuntime)
        .values(
            {
                "schedule": sa.func.coalesce(
                    params["schedule"], DwcPkmnPlazaRuntime.schedule
                ),
                "vip": sa.func.coalesce(params["vip"], DwcPkmnPlazaRuntime.vip),
                "questionnaire": sa.func.coalesce(
                    params["questionnaire"],
                    DwcPkmnPlazaRuntime.questionnaire,
                ),
            }
        )
        .where(DwcPkmnPlazaRuntime.singleton)
        .returning(DwcPkmnPlazaRuntime.singleton)
        .execution_options(synchronize_session=False)
    )


def insert_pkmn_plaza_profiles(db: Session, params):
    incoming = pg.insert(DwcPkmnPlazaProfiles).values(
        {"pid": sa.bindparam("pid"), "data": sa.bindparam("data")}
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["pid"], set_={"data": incoming.excluded.data}
        ).execution_options(dml_strategy="orm"),
        params,
    )


def insert_pkmn_plaza_submissions(db: Session, params):
    return db.execute(
        pg.insert(DwcPkmnPlazaSubmissions)
        .values(
            {
                "pid": sa.bindparam("pid"),
                "request_context": sa.bindparam("context"),
                "serial": sa.bindparam("serial"),
                "question": sa.bindparam("question"),
                "answer": sa.bindparam("answer"),
                "ot": sa.bindparam("ot"),
                "gender": sa.bindparam("gender"),
                "country": sa.bindparam("country"),
                "region": sa.bindparam("region"),
            }
        )
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_pkmn_plaza_runtime(db: Session):
    return db.execute(
        sa.select(
            DwcPkmnPlazaRuntime.schedule,
            DwcPkmnPlazaRuntime.vip,
            DwcPkmnPlazaRuntime.questionnaire,
        )
        .select_from(DwcPkmnPlazaRuntime)
        .where(DwcPkmnPlazaRuntime.singleton)
    )
