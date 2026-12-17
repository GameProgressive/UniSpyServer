import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session, aliased

from backends.library.database.protocols.sony_computer_entertainment import (
    SceDmeClients,
    SceMasSessions,
    SceMlsGameWorldPlayers,
    SceMlsGameWorlds,
)


def select_dme_clients(db: Session, params):
    return db.execute(
        sa.select(sa.func.count())
        .select_from(SceDmeClients)
        .where(SceDmeClients.world_id == sa.bindparam("world")),
        params,
    )


def insert_dme_clients(db: Session, params):
    return db.execute(
        pg.insert(SceDmeClients)
        .values(
            {
                "connection_id": sa.bindparam("connection"),
                "accountid": sa.bindparam("account"),
                "world_id": sa.bindparam("world"),
                "app_id": sa.bindparam("app"),
                "player_id": sa.bindparam("slot"),
                "peer_ip": sa.bindparam("ip"),
                "ready": sa.bindparam("ready"),
                "token_hash": sa.bindparam("token"),
            }
        )
        .execution_options(dml_strategy="orm"),
        params,
    )


def delete_dme_clients(db: Session, params):
    return db.execute(
        sa.delete(SceDmeClients)
        .where(SceDmeClients.connection_id == sa.bindparam("old"))
        .execution_options(synchronize_session=False),
        params,
    )


def select_mls_game_worlds(db: Session, params):
    return db.execute(
        sa.select(sa.literal(1))
        .select_from(SceMlsGameWorlds)
        .where(
            sa.and_(
                (SceMlsGameWorlds.world_id == sa.bindparam("world")),
                (SceMlsGameWorlds.app_id == sa.bindparam("app")),
                (SceMlsGameWorlds.status != sa.literal(3)),
                sa.or_(
                    (SceMlsGameWorlds.host_accountid == sa.bindparam("account")),
                    sa.select(sa.literal(1))
                    .select_from(SceMlsGameWorldPlayers)
                    .where(
                        sa.and_(
                            (
                                SceMlsGameWorldPlayers.world_id
                                == SceMlsGameWorlds.world_id
                            ),
                            (
                                SceMlsGameWorldPlayers.accountid
                                == sa.bindparam("account")
                            ),
                        )
                    )
                    .exists(),
                ),
            )
        )
        .with_for_update(),
        params,
    )


def select_dme_clients_admit(db: Session, params):
    return db.execute(
        sa.select(
            SceDmeClients.player_id,
            SceDmeClients.accountid,
            SceDmeClients.connection_id,
        )
        .select_from(SceDmeClients)
        .where(SceDmeClients.world_id == sa.bindparam("world")),
        params,
    )


def select_dme_clients_deliver(db: Session, params):
    return db.execute(
        sa.select(
            SceDmeClients.connection_id,
            SceDmeClients.player_id,
            SceDmeClients.udp_ip,
            SceDmeClients.udp_port,
        )
        .select_from(SceDmeClients)
        .where(
            sa.and_(
                (SceDmeClients.world_id == sa.bindparam("world")),
                SceDmeClients.ready,
                SceDmeClients.token_hash.in_(
                    sa.select(SceMasSessions.token_hash)
                    .select_from(SceMasSessions)
                    .where(
                        SceMasSessions.expires_at > sa.extract("epoch", sa.func.now())
                    )
                ),
                (SceDmeClients.player_id != sa.bindparam("source")),
                (
                    SceDmeClients.recv_flag.op("&")(sa.bindparam("flag"))
                    != sa.literal(0)
                ),
            )
        ),
        params,
    )


def select_bind(db: Session, params):
    return db.execute(
        sa.select(
            sa.func.pg_advisory_xact_lock(
                sa.func.hashtextextended(sa.bindparam("endpoint"), sa.literal(0))
            )
        ),
        params,
    )


def update_dme_clients(db: Session, params):
    d_alias = aliased(SceDmeClients, name="d")
    return db.execute(
        sa.update(SceDmeClients)
        .values(
            {
                "udp_ip": params["ip"],
                "udp_port": params["port"],
            }
        )
        .where(
            sa.and_(
                (SceDmeClients.world_id == params["world"]),
                (SceDmeClients.app_id == params["app"]),
                (SceDmeClients.player_id == params["slot"]),
                (SceDmeClients.peer_ip == params["ip"]),
                sa.or_(
                    SceDmeClients.udp_ip.is_(None),
                    sa.and_(
                        (SceDmeClients.udp_ip == params["ip"]),
                        (SceDmeClients.udp_port == params["port"]),
                    ),
                ),
                sa.not_(
                    sa.select(sa.literal(1))
                    .select_from(d_alias)
                    .where(
                        sa.and_(
                            (d_alias.udp_ip == params["ip"]),
                            (d_alias.udp_port == params["port"]),
                            (d_alias.connection_id != SceDmeClients.connection_id),
                        )
                    )
                    .exists()
                ),
            )
        )
        .returning(sa.literal(1))
        .execution_options(synchronize_session=False)
    )


def select_dme_clients_udp(db: Session, params):
    return db.execute(
        sa.select(
            SceDmeClients.service,
            SceDmeClients.token_hash,
            SceDmeClients.connection_id,
            SceDmeClients.accountid,
            SceDmeClients.world_id,
            SceDmeClients.app_id,
            SceDmeClients.player_id,
            SceDmeClients.peer_ip,
            SceDmeClients.udp_ip,
            SceDmeClients.udp_port,
            SceDmeClients.ready,
            SceDmeClients.server_session,
            SceDmeClients.server_authenticated,
            SceDmeClients.recv_flag,
        )
        .select_from(SceDmeClients)
        .where(
            sa.and_(
                (SceDmeClients.udp_ip == sa.bindparam("ip")),
                (SceDmeClients.udp_port == sa.bindparam("port")),
                sa.select(sa.literal(1))
                .select_from(SceMasSessions)
                .where(
                    sa.and_(
                        (SceMasSessions.token_hash == SceDmeClients.token_hash),
                        (
                            SceMasSessions.expires_at
                            > sa.extract("epoch", sa.func.now())
                        ),
                    )
                )
                .exists(),
            )
        ),
        params,
    )


def update_dme_clients_mgcl(db: Session, params):
    return db.execute(
        sa.update(SceDmeClients)
        .values({"server_session": sa.false(), "server_authenticated": sa.false()})
        .where(SceDmeClients.connection_id == params["cid"])
        .execution_options(synchronize_session=False)
    )


def update_dme_clients_2(db: Session, params):
    return db.execute(
        sa.update(SceDmeClients)
        .values({"server_session": sa.true()})
        .where(SceDmeClients.connection_id == params["cid"])
        .execution_options(synchronize_session=False)
    )


def update_dme_clients_3(db: Session, params):
    return db.execute(
        sa.update(SceDmeClients)
        .values({"server_authenticated": sa.true()})
        .where(SceDmeClients.connection_id == params["cid"])
        .execution_options(synchronize_session=False)
    )


def delete_dme_clients_close(db: Session, params):
    return db.execute(
        sa.delete(SceDmeClients)
        .where(SceDmeClients.connection_id == sa.bindparam("id"))
        .returning(
            SceDmeClients.service,
            SceDmeClients.token_hash,
            SceDmeClients.connection_id,
            SceDmeClients.accountid,
            SceDmeClients.world_id,
            SceDmeClients.app_id,
            SceDmeClients.player_id,
            SceDmeClients.peer_ip,
            SceDmeClients.udp_ip,
            SceDmeClients.udp_port,
            SceDmeClients.ready,
            SceDmeClients.server_session,
            SceDmeClients.server_authenticated,
            SceDmeClients.recv_flag,
        )
        .execution_options(synchronize_session=False),
        params,
    )


def update_dme_clients_handle(db: Session, params):
    return db.execute(
        sa.update(SceDmeClients)
        .values({"ready": sa.true()})
        .where(SceDmeClients.connection_id == params["id"])
        .execution_options(synchronize_session=False)
    )


def update_dme_clients_4(db: Session, params):
    return db.execute(
        sa.update(SceDmeClients)
        .values({"recv_flag": params["flag"]})
        .where(SceDmeClients.connection_id == params["id"])
        .execution_options(synchronize_session=False)
    )


def select_dme_clients_handle(db: Session, params):
    return db.execute(
        sa.select(
            SceDmeClients.service,
            SceDmeClients.token_hash,
            SceDmeClients.connection_id,
            SceDmeClients.accountid,
            SceDmeClients.world_id,
            SceDmeClients.app_id,
            SceDmeClients.player_id,
            SceDmeClients.peer_ip,
            SceDmeClients.udp_ip,
            SceDmeClients.udp_port,
            SceDmeClients.ready,
            SceDmeClients.server_session,
            SceDmeClients.server_authenticated,
            SceDmeClients.recv_flag,
        )
        .select_from(SceDmeClients)
        .where(SceDmeClients.connection_id == sa.bindparam("id"))
        .with_for_update(),
        params,
    )
