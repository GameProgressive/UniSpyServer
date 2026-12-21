import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session, aliased

from backends.library.database.protocols.common import (
    CommonMlsChannelPlayers,
    CommonMlsChannels,
)
from backends.library.database.protocols.sony_computer_entertainment import (
    SceDmeClients,
    SceMasAccounts,
    SceMediusConnections,
    SceMlsClans,
    SceMlsConnections,
    SceMlsGameWorldPlayers,
    SceMlsGameWorlds,
)


def select_mas_accounts(db: Session, params):
    return db.execute(
        sa.select(SceMasAccounts.accountid)
        .select_from(SceMasAccounts)
        .where(SceMasAccounts.accountid == sa.bindparam("account"))
        .with_for_update(),
        params,
    )


def select_mls_connections(db: Session, params):
    return db.scalar(
        sa.select(SceMlsConnections.connection_id)
        .select_from(SceMlsConnections)
        .where(SceMlsConnections.accountid == sa.bindparam("account"))
        .with_for_update(),
        params,
    )


def insert_mls_connections(db: Session, params):
    return db.execute(
        pg.insert(SceMlsConnections)
        .values(
            {
                "accountid": sa.bindparam("account"),
                "connection_id": sa.bindparam("id"),
                "app_id": sa.bindparam("app"),
                "token_hash": sa.bindparam("token"),
            }
        )
        .execution_options(dml_strategy="orm"),
        params,
    )


def delete_mls_connections(db: Session, params):
    return db.execute(
        sa.delete(SceMlsConnections)
        .where(SceMlsConnections.accountid == sa.bindparam("account"))
        .execution_options(synchronize_session=False),
        params,
    )


def select_mls_connections_close(db: Session, params):
    return db.scalar(
        sa.select(SceMlsConnections.accountid)
        .select_from(SceMlsConnections)
        .where(SceMlsConnections.connection_id == sa.bindparam("id"))
        .with_for_update(),
        params,
    )


def delete_mls_connections_close(db: Session, params):
    return db.execute(
        sa.delete(SceMlsConnections)
        .where(SceMlsConnections.connection_id == sa.bindparam("id"))
        .execution_options(synchronize_session=False),
        params,
    )


def select_mls_connections_handle(db: Session, params):
    return db.scalar(
        sa.select(SceMlsConnections.accountid)
        .select_from(SceMlsConnections)
        .where(SceMlsConnections.connection_id == sa.bindparam("id"))
        .with_for_update(),
        params,
    )


def select_create(db: Session):
    return db.execute(
        sa.select(sa.func.pg_advisory_xact_lock(sa.literal(10078), sa.literal(1)))
    )


def insert_mls_game_worlds(db: Session, params):
    return db.scalar(
        pg.insert(SceMlsGameWorlds)
        .from_select(
            [
                "app_id",
                "name",
                "host_accountid",
                "min_players",
                "max_players",
                "game_level",
                "player_skill_level",
                "rules_set",
                "gen_field1",
                "gen_field2",
                "gen_field3",
                "game_host_type",
                "attributes",
                "game_password",
                "grant_envelope",
            ],
            sa.select(
                sa.bindparam("app"),
                sa.bindparam("name"),
                sa.bindparam("owner"),
                sa.bindparam("minimum"),
                sa.bindparam("maximum"),
                sa.bindparam("level"),
                sa.bindparam("skill"),
                sa.bindparam("rules"),
                sa.bindparam("g1"),
                sa.bindparam("g2"),
                sa.bindparam("g3"),
                sa.bindparam("host"),
                sa.bindparam("attrs"),
                sa.bindparam("password"),
                sa.bindparam("envelope"),
            ).where(
                sa.and_(
                    (
                        sa.select(sa.func.count())
                        .select_from(SceMlsGameWorlds)
                        .scalar_subquery()
                        < sa.literal(4096)
                    ),
                    (
                        sa.select(sa.func.count())
                        .select_from(SceMlsGameWorlds)
                        .where(SceMlsGameWorlds.app_id == sa.bindparam("app"))
                        .scalar_subquery()
                        < sa.literal(128)
                    ),
                    (
                        sa.select(sa.func.count())
                        .select_from(SceMlsGameWorlds)
                        .where(SceMlsGameWorlds.host_accountid == sa.bindparam("owner"))
                        .scalar_subquery()
                        < sa.literal(16)
                    ),
                )
            ),
            include_defaults=False,
        )
        .returning(SceMlsGameWorlds.world_id)
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_mls_game_worlds(db: Session, params):
    return db.execute(
        sa.select(SceMlsGameWorlds.world_id)
        .select_from(
            sa.join(
                SceMlsGameWorlds,
                SceMlsGameWorldPlayers,
                (SceMlsGameWorldPlayers.world_id == SceMlsGameWorlds.world_id),
            )
        )
        .where(SceMlsGameWorldPlayers.accountid == sa.bindparam("account"))
        .with_for_update(of=[SceMlsGameWorlds]),
        params,
    )


def delete_mls_game_world_players(db: Session, params):
    return db.scalar(
        sa.delete(SceMlsGameWorldPlayers)
        .where(SceMlsGameWorldPlayers.accountid == sa.bindparam("account"))
        .returning(SceMlsGameWorldPlayers.world_id)
        .execution_options(synchronize_session=False),
        params,
    )


def update_mls_game_worlds(db: Session, params):
    return db.execute(
        sa.update(SceMlsGameWorlds)
        .values(
            {
                "player_count": sa.select(sa.func.count())
                .select_from(SceMlsGameWorldPlayers)
                .where(SceMlsGameWorldPlayers.world_id == params["old"])
                .scalar_subquery()
            }
        )
        .where(SceMlsGameWorlds.world_id == params["old"])
        .execution_options(synchronize_session=False)
    )


def select_mls_game_worlds_join(db: Session, params):
    return db.execute(
        sa.select(
            SceMlsGameWorlds.world_id,
            SceMlsGameWorlds.status,
            SceMlsGameWorlds.game_password,
            SceMlsGameWorlds.grant_envelope,
            SceMlsGameWorlds.max_players,
        )
        .select_from(SceMlsGameWorlds)
        .where(
            sa.and_(
                (SceMlsGameWorlds.app_id == sa.bindparam("app")),
                sa.or_(
                    (SceMlsGameWorlds.world_id == sa.bindparam("world")),
                    (
                        SceMlsGameWorlds.world_id
                        == sa.select(SceMlsGameWorldPlayers.world_id)
                        .select_from(SceMlsGameWorldPlayers)
                        .where(
                            SceMlsGameWorldPlayers.accountid == sa.bindparam("account")
                        )
                        .scalar_subquery()
                    ),
                ),
            )
        )
        .order_by(SceMlsGameWorlds.world_id)
        .with_for_update(),
        params,
    )


def insert_mls_game_world_players(db: Session, params):
    return db.execute(
        pg.insert(SceMlsGameWorldPlayers)
        .values(
            {"world_id": sa.bindparam("world"), "accountid": sa.bindparam("account")}
        )
        .execution_options(dml_strategy="orm"),
        params,
    )


def update_mls_game_worlds_join(db: Session, params):
    return db.execute(
        sa.update(SceMlsGameWorlds)
        .values({"player_count": params["count"]})
        .where(SceMlsGameWorlds.world_id == params["world"])
        .execution_options(synchronize_session=False)
    )


def select_mls_game_world_players(db: Session, params):
    return db.execute(
        sa.select(
            sa.func.count(),
            sa.func.bool_or(
                SceMlsGameWorldPlayers.accountid == sa.bindparam("account")
            ),
        )
        .select_from(SceMlsGameWorldPlayers)
        .where(SceMlsGameWorldPlayers.world_id == sa.bindparam("world")),
        params,
    )


def update_mls_game_worlds_report(db: Session, params):
    return db.scalar(
        sa.update(SceMlsGameWorlds)
        .values(
            {
                "status": params["status"],
                "player_count": params["count"],
            }
        )
        .where(
            sa.and_(
                (SceMlsGameWorlds.world_id == params["world"]),
                (SceMlsGameWorlds.app_id == params["app"]),
                (SceMlsGameWorlds.host_accountid == params["account"]),
                (SceMlsGameWorlds.status != sa.literal("closed")),
            )
        )
        .returning(SceMlsGameWorlds.world_id)
        .execution_options(synchronize_session=False)
    )


def delete_dme_clients(db: Session, params):
    return db.execute(
        sa.delete(SceDmeClients)
        .where(SceDmeClients.world_id == sa.bindparam("world"))
        .execution_options(synchronize_session=False),
        params,
    )


def delete_mls_game_world_players_report(db: Session, params):
    return db.execute(
        sa.delete(SceMlsGameWorldPlayers)
        .where(SceMlsGameWorldPlayers.world_id == sa.bindparam("world"))
        .execution_options(synchronize_session=False),
        params,
    )


def select_mls_game_worlds_listing(db: Session, params):
    return db.execute(
        sa.select(
            SceMlsGameWorlds.world_id,
            SceMlsGameWorlds.app_id,
            SceMlsGameWorlds.name,
            SceMlsGameWorlds.status,
            SceMlsGameWorlds.host_accountid,
            SceMlsGameWorlds.min_players,
            SceMlsGameWorlds.max_players,
            SceMlsGameWorlds.game_level,
            SceMlsGameWorlds.player_skill_level,
            SceMlsGameWorlds.rules_set,
            SceMlsGameWorlds.gen_field1,
            SceMlsGameWorlds.gen_field2,
            SceMlsGameWorlds.gen_field3,
            SceMlsGameWorlds.game_host_type,
            SceMlsGameWorlds.attributes,
            SceMlsGameWorlds.game_password,
            SceMlsGameWorlds.player_count,
            SceMlsGameWorlds.created_at,
        )
        .select_from(SceMlsGameWorlds)
        .where(
            sa.and_(
                (SceMlsGameWorlds.app_id == sa.bindparam("app")),
                sa.or_(
                    sa.not_(sa.bindparam("extended")),
                    SceMlsGameWorlds.status.in_(
                        [sa.literal("open"), sa.literal("active")]
                    ),
                ),
            )
        )
        .order_by(SceMlsGameWorlds.world_id)
        .limit(sa.bindparam("size"))
        .offset(sa.bindparam("offset")),
        params,
    )


def select_mls_clans(db: Session, params):
    return db.scalar(
        sa.select(sa.literal(1))
        .select_from(SceMlsClans)
        .where(SceMlsClans.leader_accountid == sa.bindparam("account")),
        params,
    )


def insert_mls_clans(db: Session, params):
    return db.scalar(
        pg.insert(SceMlsClans)
        .values(
            {
                "app_id": sa.bindparam("app"),
                "name": sa.bindparam("name"),
                "leader_accountid": sa.bindparam("account"),
            }
        )
        .on_conflict_do_nothing()
        .returning(SceMlsClans.clan_id)
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_mls_clans_clan(db: Session, params):
    return db.execute(
        sa.select(
            SceMlsClans.clan_id,
            SceMlsClans.app_id,
            SceMlsClans.name,
            SceMlsClans.leader_accountid,
            SceMlsClans.created_at,
            SceMasAccounts.username,
            CommonMlsChannelPlayers.channel_id,
        )
        .select_from(
            sa.join(
                sa.join(
                    SceMlsClans,
                    SceMasAccounts,
                    (SceMasAccounts.accountid == SceMlsClans.leader_accountid),
                ),
                CommonMlsChannelPlayers,
                (CommonMlsChannelPlayers.accountid == SceMlsClans.leader_accountid),
                isouter=True,
            )
        )
        .where(
            sa.and_(
                (SceMlsClans.app_id == sa.bindparam("app")),
                (SceMlsClans.leader_accountid == sa.bindparam("account")),
            )
        ),
        params,
    )


def select_mas_accounts_query(db: Session, params):
    return db.scalar(
        sa.select(SceMasAccounts.username)
        .select_from(SceMasAccounts)
        .where(SceMasAccounts.accountid == sa.bindparam("account")),
        params,
    )


def insert_mls_channels(db: Session, params):
    return db.execute(
        pg.insert(CommonMlsChannels)
        .values(
            {
                "app_id": sa.bindparam("app"),
                "name": sa.bindparam("name"),
                "max_players": sa.bindparam("size"),
            }
        )
        .on_conflict_do_nothing(index_elements=["app_id", "name"])
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_mls_channels(db: Session, params):
    return db.execute(
        sa.select(
            CommonMlsChannels.channelid,
            CommonMlsChannels.name,
            CommonMlsChannels.max_players,
            sa.func.count(CommonMlsChannelPlayers.accountid).label("players"),
        )
        .select_from(
            sa.join(
                CommonMlsChannels,
                CommonMlsChannelPlayers,
                (CommonMlsChannelPlayers.channel_id == CommonMlsChannels.channelid),
                isouter=True,
            )
        )
        .where(CommonMlsChannels.app_id == sa.bindparam("app"))
        .group_by(CommonMlsChannels.channelid)
        .order_by(CommonMlsChannels.channelid)
        .limit(sa.literal(256)),
        params,
    )


def select_mls_channels_join(db: Session, params):
    return db.scalar(
        sa.select(CommonMlsChannels.max_players)
        .select_from(CommonMlsChannels)
        .where(
            sa.and_(
                (CommonMlsChannels.channelid == sa.bindparam("lobby")),
                (CommonMlsChannels.app_id == sa.bindparam("app")),
            )
        )
        .with_for_update(),
        params,
    )


def select_mls_channel_players(db: Session, params):
    return db.execute(
        sa.select(sa.func.count())
        .select_from(CommonMlsChannelPlayers)
        .where(
            sa.and_(
                (CommonMlsChannelPlayers.channel_id == sa.bindparam("lobby")),
                (CommonMlsChannelPlayers.accountid != sa.bindparam("account")),
            )
        ),
        params,
    ).scalar_one()


def insert_mls_channel_players(db: Session, params):
    incoming = pg.insert(CommonMlsChannelPlayers).values(
        {"channel_id": sa.bindparam("lobby"), "accountid": sa.bindparam("account")}
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["accountid"],
            set_={
                "channel_id": incoming.excluded.channel_id,
                "joined_at": incoming.excluded.joined_at,
            },
        ).execution_options(dml_strategy="orm"),
        params,
    )


def select_mls_channels_players(db: Session, params):
    return db.execute(
        sa.select(
            CommonMlsChannels.name, SceMasAccounts.accountid, SceMasAccounts.username
        )
        .select_from(
            sa.join(
                sa.join(
                    CommonMlsChannels,
                    CommonMlsChannelPlayers,
                    (CommonMlsChannelPlayers.channel_id == CommonMlsChannels.channelid),
                ),
                SceMasAccounts,
                (SceMasAccounts.accountid == CommonMlsChannelPlayers.accountid),
            )
        )
        .where(
            sa.and_(
                (CommonMlsChannels.channelid == sa.bindparam("lobby")),
                (CommonMlsChannels.app_id == sa.bindparam("app")),
            )
        )
        .order_by(CommonMlsChannelPlayers.joined_at, CommonMlsChannelPlayers.accountid)
        .limit(sa.literal(4096)),
        params,
    )


def select_mls_connections_chat(db: Session, params):
    # Scope both endpoints to this application. A whisper does not require a lobby.
    sender_alias = aliased(SceMlsConnections, name="sender")
    own_alias = aliased(CommonMlsChannelPlayers, name="own")
    return db.execute(
        sa.select(
            SceMlsConnections.connection_id,
            SceMlsConnections.accountid,
            SceMasAccounts.username,
        )
        .select_from(
            sa.join(
                sa.join(
                    sa.join(
                        SceMlsConnections,
                        SceMediusConnections,
                        sa.and_(
                            (SceMediusConnections.service == sa.literal("mls")),
                            (
                                SceMediusConnections.connection_id
                                == SceMlsConnections.connection_id
                            ),
                        ),
                    ),
                    sender_alias,
                    sa.and_(
                        (sender_alias.accountid == sa.bindparam("sender")),
                        (sender_alias.app_id == SceMlsConnections.app_id),
                        (sender_alias.connection_id == sa.bindparam("source")),
                    ),
                ),
                SceMasAccounts,
                (SceMasAccounts.accountid == sender_alias.accountid),
            )
        )
        .where(
            sa.and_(
                (SceMlsConnections.app_id == sa.bindparam("app")),
                sa.or_(
                    sa.and_(
                        sa.bindparam("direct"),
                        (SceMlsConnections.accountid == sa.bindparam("target")),
                    ),
                    sa.and_(
                        sa.not_(sa.bindparam("direct")),
                        sa.select(sa.literal(1))
                        .select_from(
                            sa.join(
                                CommonMlsChannelPlayers,
                                own_alias,
                                (
                                    own_alias.channel_id
                                    == CommonMlsChannelPlayers.channel_id
                                ),
                            )
                        )
                        .where(
                            sa.and_(
                                (own_alias.accountid == sender_alias.accountid),
                                (
                                    CommonMlsChannelPlayers.accountid
                                    == SceMlsConnections.accountid
                                ),
                            )
                        )
                        .exists(),
                    ),
                ),
            )
        )
        .limit(sa.literal(4096)),
        params,
    )
