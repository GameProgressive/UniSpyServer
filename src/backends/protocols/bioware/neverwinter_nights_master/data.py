import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.protocols.bioware import (
    BiowareBiomasterAccounts,
    BiowareBiomasterAvailability,
    BiowareBiomasterBuddies,
    BiowareBiomasterCdkeys,
    BiowareBiomasterPresence,
    BiowareBiomasterServers,
)


def select_biomaster_buddies(db: Session, params):
    return db.execute(
        sa.select(
            BiowareBiomasterBuddies.buddy,
            sa.func.host(BiowareBiomasterPresence.ip).label("ip"),
            BiowareBiomasterPresence.game_port,
        )
        .select_from(
            sa.join(
                BiowareBiomasterBuddies,
                BiowareBiomasterPresence,
                (BiowareBiomasterBuddies.buddy == BiowareBiomasterPresence.account),
                isouter=True,
            )
        )
        .where(
            BiowareBiomasterBuddies.account == sa.bindparam("account", type_=sa.Text)
        )
        .order_by(BiowareBiomasterBuddies.buddy)
        .limit(sa.literal(8188)),
        params,
    )


def select_update(db: Session, params):
    return db.execute(
        sa.select(
            sa.func.pg_advisory_xact_lock(
                sa.func.hashtextextended(
                    sa.bindparam("account", type_=sa.Text), sa.literal(5121)
                )
            )
        ),
        params,
    )


def delete_biomaster_buddies(db: Session, params):
    return db.execute(
        sa.delete(BiowareBiomasterBuddies)
        .where(
            sa.and_(
                (
                    BiowareBiomasterBuddies.account
                    == sa.bindparam("account", type_=sa.Text)
                ),
                (BiowareBiomasterBuddies.buddy == sa.bindparam("buddy")),
            )
        )
        .execution_options(synchronize_session=False),
        params,
    )


def insert_biomaster_buddies(db: Session, params):
    return db.execute(
        pg.insert(BiowareBiomasterBuddies)
        .values(
            {
                "account": sa.bindparam("account", type_=sa.Text),
                "buddy": sa.bindparam("buddy"),
            }
        )
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_biomaster_buddies_update(db: Session, params):
    return db.execute(
        sa.select(
            sa.func.coalesce(
                sa.func.sum(
                    sa.func.octet_length(BiowareBiomasterBuddies.buddy) + sa.literal(8)
                ),
                sa.literal(0),
            ).label("used"),
            sa.func.bool_or(
                BiowareBiomasterBuddies.buddy == sa.bindparam("buddy")
            ).label("present"),
        )
        .select_from(BiowareBiomasterBuddies)
        .where(
            BiowareBiomasterBuddies.account == sa.bindparam("account", type_=sa.Text)
        ),
        params,
    )


def select_set_availability(db: Session):
    return db.execute(
        sa.select(
            sa.func.pg_advisory_xact_lock(
                sa.func.hashtextextended(
                    sa.literal("bioware.availability"), sa.literal(0)
                )
            )
        )
    )


def delete_biomaster_availability(db: Session):
    return db.execute(
        sa.delete(BiowareBiomasterAvailability)
        .where(BiowareBiomasterAvailability.expires_at <= sa.func.now())
        .execution_options(synchronize_session=False)
    )


def insert_biomaster_availability(db: Session, params):
    incoming = pg.insert(BiowareBiomasterAvailability).from_select(
        ["account", "availability", "expires_at"],
        sa.select(
            sa.bindparam("account", type_=sa.Text),
            sa.bindparam("value"),
            (
                sa.func.now()
                + (sa.bindparam("ttl") * sa.cast(sa.literal("1 second"), pg.INTERVAL))
            ),
        ).where(
            sa.or_(
                sa.select(sa.literal(1))
                .select_from(BiowareBiomasterAvailability)
                .where(
                    BiowareBiomasterAvailability.account
                    == sa.bindparam("account", type_=sa.Text)
                )
                .exists(),
                (
                    sa.select(sa.func.count())
                    .select_from(BiowareBiomasterAvailability)
                    .scalar_subquery()
                    < sa.bindparam("max")
                ),
            )
        ),
        include_defaults=False,
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["account"],
            set_={
                "availability": incoming.excluded.availability,
                "expires_at": incoming.excluded.expires_at,
            },
        )
        .returning(BiowareBiomasterAvailability.account)
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_biomaster_availability(db: Session, params):
    return db.execute(
        sa.select(BiowareBiomasterAvailability.availability)
        .select_from(BiowareBiomasterAvailability)
        .where(
            sa.and_(
                (
                    BiowareBiomasterAvailability.account
                    == sa.bindparam("account", type_=sa.Text)
                ),
                (BiowareBiomasterAvailability.expires_at > sa.func.now()),
            )
        ),
        params,
    )


def select_reap(db: Session):
    return db.execute(
        sa.select(
            sa.func.pg_advisory_xact_lock(
                sa.func.hashtextextended(sa.literal("bioware.registry"), sa.literal(0))
            )
        )
    )


def with_biomaster_servers(db: Session):
    expired_cte = (
        sa.delete(BiowareBiomasterServers)
        .where(BiowareBiomasterServers.expires_at <= sa.func.now())
        .returning(BiowareBiomasterServers.ip, BiowareBiomasterServers.port)
        .execution_options(synchronize_session=False)
        .cte("expired")
    )
    s_ref = expired_cte.alias("s")
    return db.execute(
        sa.delete(BiowareBiomasterPresence)
        .where(
            sa.and_(
                (BiowareBiomasterPresence.ip == s_ref.c.ip),
                (BiowareBiomasterPresence.port == s_ref.c.port),
            )
        )
        .execution_options(synchronize_session=False)
    )


def delete_biomaster_presence(db: Session):
    return db.execute(
        sa.delete(BiowareBiomasterPresence)
        .where(BiowareBiomasterPresence.expires_at <= sa.func.now())
        .execution_options(synchronize_session=False)
    )


def update_biomaster_presence(db: Session, params):
    return db.execute(
        sa.update(BiowareBiomasterPresence)
        .values({"expires_at": sa.null()})
        .where(
            sa.and_(
                (BiowareBiomasterPresence.ip == sa.cast(params["ip"], pg.INET)),
                (BiowareBiomasterPresence.port == params["port"]),
                BiowareBiomasterPresence.expires_at.is_not(None),
            )
        )
        .execution_options(synchronize_session=False)
    )


def insert_biomaster_servers(db: Session, params):
    incoming = pg.insert(BiowareBiomasterServers).from_select(
        ["ip", "port", "lport", "expires_at"],
        sa.select(
            sa.cast(sa.bindparam("ip"), pg.INET),
            sa.bindparam("port"),
            sa.bindparam("game_port"),
            (
                sa.func.now()
                + (sa.bindparam("ttl") * sa.cast(sa.literal("1 second"), pg.INTERVAL))
            ),
        ).where(
            sa.or_(
                sa.select(sa.literal(1))
                .select_from(BiowareBiomasterServers)
                .where(
                    sa.and_(
                        (
                            BiowareBiomasterServers.ip
                            == sa.cast(sa.bindparam("ip"), pg.INET)
                        ),
                        (BiowareBiomasterServers.port == sa.bindparam("port")),
                    )
                )
                .exists(),
                (
                    sa.select(sa.func.count())
                    .select_from(BiowareBiomasterServers)
                    .scalar_subquery()
                    < sa.bindparam("limit")
                ),
            )
        ),
        include_defaults=False,
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["ip", "port"],
            set_={
                "lport": incoming.excluded.lport,
                "expires_at": incoming.excluded.expires_at,
                "platform": sa.literal(0),
                "gametype": sa.literal(0),
                "build": sa.literal(0),
                "gamespy": sa.literal(0),
                "expansion": sa.literal(0),
                "modulename": sa.null(),
            },
        )
        .returning(BiowareBiomasterServers.port)
        .execution_options(dml_strategy="orm"),
        params,
    )


def insert_biomaster_presence(db: Session, params):
    x = sa.select(sa.literal(1)).subquery("x")
    incoming = pg.insert(BiowareBiomasterPresence).from_select(
        ["account", "ip", "port", "game_port", "public_keys", "expires_at"],
        sa.select(
            sa.bindparam("account", type_=sa.Text),
            sa.cast(sa.bindparam("ip"), pg.INET),
            sa.bindparam("port"),
            sa.func.coalesce(BiowareBiomasterServers.lport, sa.bindparam("claimed")),
            sa.cast(sa.bindparam("keys"), sa.ARRAY(sa.Text)),
            sa.case(
                (
                    BiowareBiomasterServers.ip.is_(None),
                    (
                        sa.func.now()
                        + (
                            sa.bindparam("ttl")
                            * sa.cast(sa.literal("1 second"), pg.INTERVAL)
                        )
                    ),
                )
            ),
        )
        .select_from(
            sa.join(
                x,
                BiowareBiomasterServers,
                sa.and_(
                    (
                        BiowareBiomasterServers.ip
                        == sa.cast(sa.bindparam("ip"), pg.INET)
                    ),
                    (BiowareBiomasterServers.port == sa.bindparam("port")),
                ),
                isouter=True,
            )
        )
        .where(
            sa.or_(
                sa.select(sa.literal(1))
                .select_from(BiowareBiomasterPresence)
                .where(
                    BiowareBiomasterPresence.account
                    == sa.bindparam("account", type_=sa.Text)
                )
                .exists(),
                (
                    sa.select(sa.func.count())
                    .select_from(BiowareBiomasterPresence)
                    .scalar_subquery()
                    < sa.bindparam("maximum")
                ),
            )
        ),
        include_defaults=False,
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["account"],
            set_={
                "ip": incoming.excluded.ip,
                "port": incoming.excluded.port,
                "game_port": incoming.excluded.game_port,
                "public_keys": incoming.excluded.public_keys,
                "expires_at": incoming.excluded.expires_at,
            },
        )
        .returning(BiowareBiomasterPresence.account)
        .execution_options(dml_strategy="orm"),
        params,
    )


def insert_biomaster_cdkeys(db: Session, params):
    incoming = pg.insert(BiowareBiomasterCdkeys).values(
        {
            "publickey": sa.bindparam("key"),
            "expansion": sa.bindparam("expansion"),
            "first_account": sa.bindparam("account", type_=sa.Text),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["publickey"], set_={"last_seen": sa.func.now()}
        )
        .returning(BiowareBiomasterCdkeys.status)
        .execution_options(dml_strategy="orm"),
        params,
    )


def update_biomaster_servers(db: Session, assignments, params):
    return db.execute(
        sa.update(BiowareBiomasterServers)
        .values(
            {
                "expires_at": (
                    sa.func.now()
                    + (params["ttl"] * sa.cast(sa.literal("1 second"), pg.INTERVAL))
                ),
                **assignments,
            }
        )
        .where(
            sa.and_(
                (BiowareBiomasterServers.ip == sa.cast(params["ip"], pg.INET)),
                (BiowareBiomasterServers.port == params["port"]),
            )
        )
        .execution_options(synchronize_session=False),
    )


def delete_biomaster_presence_registry(db: Session, params):
    return db.execute(
        sa.delete(BiowareBiomasterPresence)
        .where(
            sa.and_(
                (BiowareBiomasterPresence.ip == sa.cast(sa.bindparam("ip"), pg.INET)),
                (BiowareBiomasterPresence.port == sa.bindparam("port")),
            )
        )
        .execution_options(synchronize_session=False),
        params,
    )


def delete_biomaster_servers(db: Session, params):
    return db.execute(
        sa.delete(BiowareBiomasterServers)
        .where(
            sa.and_(
                (BiowareBiomasterServers.ip == sa.cast(sa.bindparam("ip"), pg.INET)),
                (BiowareBiomasterServers.port == sa.bindparam("port")),
            )
        )
        .execution_options(synchronize_session=False),
        params,
    )


def delete_biomaster_presence_2(db: Session, params):
    return db.execute(
        sa.delete(BiowareBiomasterPresence)
        .where(
            sa.and_(
                (BiowareBiomasterPresence.ip == sa.cast(sa.bindparam("ip"), pg.INET)),
                (BiowareBiomasterPresence.port == sa.bindparam("port")),
                BiowareBiomasterPresence.public_keys.op("&&")(
                    sa.cast(sa.bindparam("keys"), sa.ARRAY(sa.Text))
                ),
            )
        )
        .execution_options(synchronize_session=False),
        params,
    )


def insert_biomaster_accounts(db: Session, params):
    return db.execute(
        pg.insert(BiowareBiomasterAccounts)
        .values(
            {
                "name": sa.bindparam("name"),
                "account_grant": sa.bindparam("digest"),
                "grant_envelope": sa.bindparam("envelope"),
            }
        )
        .on_conflict_do_nothing()
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_biomaster_accounts(db: Session, params):
    return db.execute(
        sa.select(
            BiowareBiomasterAccounts.account_grant,
            BiowareBiomasterAccounts.grant_envelope,
            BiowareBiomasterAccounts.email,
        )
        .select_from(BiowareBiomasterAccounts)
        .where(BiowareBiomasterAccounts.name == sa.bindparam("name")),
        params,
    )


def insert_biomaster_accounts_create(db: Session, params):
    return db.execute(
        pg.insert(BiowareBiomasterAccounts)
        .values(
            {
                "name": sa.bindparam("name"),
                "account_grant": sa.bindparam("digest"),
                "grant_envelope": sa.bindparam("envelope"),
                "email": sa.bindparam("email"),
            }
        )
        .on_conflict_do_nothing()
        .returning(BiowareBiomasterAccounts.name)
        .execution_options(dml_strategy="orm"),
        params,
    )
