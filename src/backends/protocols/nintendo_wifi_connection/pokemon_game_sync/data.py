import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.protocols.nintendo_wifi_connection import (
    DwcPkmnGamesyncPlayers,
    DwcPkmnGamesyncSessions,
)


def delete_pkmn_gamesync_sessions(db: Session):
    return db.execute(
        sa.delete(DwcPkmnGamesyncSessions)
        .where(DwcPkmnGamesyncSessions.expires_at <= sa.func.now())
        .execution_options(synchronize_session=False)
    )


def insert_pkmn_gamesync_sessions(db: Session, params):
    return db.execute(
        pg.insert(DwcPkmnGamesyncSessions)
        .values(
            {
                "owner_id": sa.bindparam("owner"),
                "token_digest": sa.bindparam("digest"),
                "expires_at": (
                    sa.func.now()
                    + (
                        sa.bindparam("ttl")
                        * sa.cast(sa.literal("1 second"), pg.INTERVAL)
                    )
                ),
            }
        )
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_pkmn_gamesync_sessions(db: Session, params):
    return db.scalar(
        sa.select(DwcPkmnGamesyncSessions.owner_id)
        .select_from(DwcPkmnGamesyncSessions)
        .where(
            sa.and_(
                (DwcPkmnGamesyncSessions.token_digest == sa.bindparam("digest")),
                (DwcPkmnGamesyncSessions.expires_at > sa.func.now()),
            )
        ),
        params,
    )


def update_pkmn_gamesync_players(db: Session, params):
    return db.execute(
        sa.update(DwcPkmnGamesyncPlayers)
        .values(
            {
                "status": sa.literal(1),
                "updated_at": sa.func.now(),
                "uploaded_save": params["body"],
                "dream_world": params["dream"],
                "rom_code": sa.func.coalesce(
                    params["rom"], DwcPkmnGamesyncPlayers.rom_code
                ),
                "language_code": sa.func.coalesce(
                    params["lang"],
                    DwcPkmnGamesyncPlayers.language_code,
                ),
            }
        )
        .where(
            sa.and_(
                (DwcPkmnGamesyncPlayers.gsid == params["gsid"]),
                (DwcPkmnGamesyncPlayers.owner_id == params["owner"]),
            )
        )
        .execution_options(synchronize_session=False)
    )


def insert_pkmn_gamesync_players(db: Session, params):
    return db.scalar(
        pg.insert(DwcPkmnGamesyncPlayers)
        .values(
            {
                "gsid": sa.bindparam("gsid"),
                "owner_id": sa.bindparam("owner"),
                "rom_code": sa.bindparam("rom"),
                "language_code": sa.bindparam("lang"),
                "dream_world": sa.bindparam("dream"),
                "status": sa.bindparam("status"),
                "uploaded_save": sa.bindparam("body"),
            }
        )
        .on_conflict_do_nothing()
        .returning(DwcPkmnGamesyncPlayers.gsid)
        .execution_options(dml_strategy="orm"),
        params,
    )


def update_pkmn_gamesync_players_handle(db: Session, params):
    return db.execute(
        sa.update(DwcPkmnGamesyncPlayers)
        .values(
            {
                "status": sa.literal(0),
                "updated_at": sa.func.now(),
                "download_payload": sa.case(
                    (params["clear"], sa.null()),
                    else_=DwcPkmnGamesyncPlayers.download_payload,
                ),
            }
        )
        .where(
            sa.and_(
                (DwcPkmnGamesyncPlayers.gsid == params["gsid"]),
                (DwcPkmnGamesyncPlayers.owner_id == params["owner"]),
            )
        )
        .execution_options(synchronize_session=False)
    )


def select_pkmn_gamesync_players(db: Session, params):
    return db.execute(
        sa.select(
            DwcPkmnGamesyncPlayers.gsid,
            DwcPkmnGamesyncPlayers.owner_id,
            DwcPkmnGamesyncPlayers.status,
            DwcPkmnGamesyncPlayers.rom_code,
            DwcPkmnGamesyncPlayers.language_code,
            DwcPkmnGamesyncPlayers.dream_world,
            DwcPkmnGamesyncPlayers.uploaded_save,
            DwcPkmnGamesyncPlayers.download_payload,
            DwcPkmnGamesyncPlayers.memory_link_payload,
            DwcPkmnGamesyncPlayers.sleepy_bitlist,
            DwcPkmnGamesyncPlayers.updated_at,
        )
        .select_from(DwcPkmnGamesyncPlayers)
        .where(
            sa.and_(
                (DwcPkmnGamesyncPlayers.gsid == sa.bindparam("gsid")),
                (DwcPkmnGamesyncPlayers.owner_id == sa.bindparam("owner")),
            )
        )
        .with_for_update(),
        params,
    )
