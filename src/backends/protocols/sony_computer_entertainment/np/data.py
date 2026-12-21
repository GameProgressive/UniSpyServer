import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session, aliased

from backends.library.database.protocols.sony_computer_entertainment import (
    SceNpAccounts,
    SceNpRelationships,
    SceNpSessions,
    SceNpWorlds,
)


def insert_np_accounts(db: Session, params):
    return db.scalar(
        pg.insert(SceNpAccounts)
        .values(
            {
                "npid": sa.bindparam("name"),
                "online_name": sa.bindparam("online"),
                "avatar_url": sa.bindparam("avatar"),
                "email": sa.bindparam("email"),
                "email_check": sa.bindparam("canonical"),
                "grant_envelope": sa.bindparam("salt"),
                "account_grant": sa.bindparam("digest"),
            }
        )
        .on_conflict_do_nothing()
        .returning(SceNpAccounts.user_id)
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_np_accounts(db: Session, params):
    return db.scalar(
        sa.select(sa.literal(1))
        .select_from(SceNpAccounts)
        .where(
            sa.func.lower(SceNpAccounts.npid) == sa.func.lower(sa.bindparam("name"))
        ),
        params,
    )


def delete_np_sessions(db: Session):
    return db.execute(
        sa.delete(SceNpSessions)
        .where(SceNpSessions.expires_at <= sa.func.now())
        .execution_options(synchronize_session=False)
    )


def insert_np_sessions(db: Session, params):
    return db.scalar(
        pg.insert(SceNpSessions)
        .values(
            {
                "user_id": sa.bindparam("uid"),
                "connection_id": sa.bindparam("connection"),
                "client_ip": sa.bindparam("ip"),
            }
        )
        .on_conflict_do_nothing()
        .returning(SceNpSessions.user_id)
        .execution_options(dml_strategy="orm"),
        params,
    )


def update_np_accounts(db: Session, params):
    return db.execute(
        sa.update(SceNpAccounts)
        .values({"last_login_at": sa.func.now()})
        .where(SceNpAccounts.user_id == params["uid"])
        .execution_options(synchronize_session=False)
    )


def select_np_accounts_login(db: Session, params):
    return db.execute(
        sa.select(
            SceNpAccounts.user_id,
            SceNpAccounts.npid,
            SceNpAccounts.grant_envelope,
            SceNpAccounts.account_grant,
            SceNpAccounts.online_name,
            SceNpAccounts.avatar_url,
            SceNpAccounts.email,
            SceNpAccounts.email_check,
            SceNpAccounts.created_at,
            SceNpAccounts.last_login_at,
        )
        .select_from(SceNpAccounts)
        .where(
            sa.func.lower(SceNpAccounts.npid) == sa.func.lower(sa.bindparam("name"))
        ),
        params,
    )


def insert_np_worlds(db: Session, params):
    return db.execute(
        pg.insert(SceNpWorlds)
        .values(
            {
                "com_id": sa.bindparam("id"),
                "server_id": sa.bindparam("srv"),
                "world_id": sa.bindparam("world"),
            }
        )
        .on_conflict_do_nothing()
        .execution_options(dml_strategy="orm"),
        params,
    )


def insert_np_worlds_discover(db: Session, params):
    return db.execute(
        pg.insert(SceNpWorlds)
        .values(
            {
                "com_id": sa.bindparam("id"),
                "server_id": sa.bindparam("srv"),
                "world_id": sa.literal(1),
            }
        )
        .on_conflict_do_nothing()
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_np_worlds(db: Session, params):
    return db.scalars(
        sa.select(SceNpWorlds.server_id)
        .select_from(SceNpWorlds)
        .distinct()
        .where(SceNpWorlds.com_id == sa.bindparam("id"))
        .order_by(SceNpWorlds.server_id)
        .limit(sa.literal(32760)),
        params,
    )


def select_np_worlds_discover(db: Session, params):
    return db.scalars(
        sa.select(SceNpWorlds.world_id)
        .select_from(SceNpWorlds)
        .where(
            sa.and_(
                (SceNpWorlds.com_id == sa.bindparam("id")),
                (SceNpWorlds.server_id == sa.bindparam("srv")),
            )
        )
        .order_by(SceNpWorlds.world_id)
        .limit(sa.literal(16380)),
        params,
    )


def update_np_sessions(db: Session, params):
    return db.scalar(
        sa.update(SceNpSessions)
        .values({"udp_port": params["port"]})
        .where(
            sa.and_(
                (SceNpSessions.user_id == params["uid"]),
                (SceNpSessions.expires_at > sa.func.now()),
                (SceNpSessions.client_ip == sa.cast(params["ip"], pg.INET)),
            )
        )
        .returning(SceNpSessions.user_id)
        .execution_options(synchronize_session=False)
    )


def select_command(db: Session):
    return db.execute(
        sa.select(sa.func.nextval(sa.literal("sce.np_ticket_serial")))
    ).scalar_one()


def update_np_sessions_command(db: Session, params):
    sessions = SceNpSessions.__table__
    accounts = SceNpAccounts.__table__
    return db.execute(
        sa.update(sessions)
        .values(
            {
                "expires_at": (
                    sa.func.now() + sa.cast(sa.literal("6 minutes"), pg.INTERVAL)
                )
            }
        )
        .where(
            sa.and_(
                (sessions.c.connection_id == params["cid"]),
                (accounts.c.user_id == sessions.c.user_id),
                (sessions.c.expires_at > sa.func.now()),
            )
        )
        .returning(sessions.c.user_id, accounts.c.npid)
    )


def select_np_sessions(db: Session, params):
    return db.execute(
        sa.select(
            sa.func.host(SceNpSessions.client_ip).label("addr"), SceNpSessions.udp_port
        )
        .select_from(
            sa.join(
                SceNpSessions,
                SceNpAccounts,
                SceNpSessions.user_id == SceNpAccounts.user_id,
            )
        )
        .where(
            sa.and_(
                (
                    sa.func.lower(SceNpAccounts.npid)
                    == sa.func.lower(sa.bindparam("name"))
                ),
                (SceNpSessions.expires_at > sa.func.now()),
                sa.not_(
                    sa.select(sa.literal(1))
                    .select_from(SceNpRelationships)
                    .where(
                        sa.and_(
                            SceNpRelationships.blocked,
                            sa.tuple_(
                                SceNpRelationships.sender, SceNpRelationships.recipient
                            ).in_(
                                [
                                    sa.tuple_(
                                        sa.bindparam("uid"), SceNpSessions.user_id
                                    ),
                                    sa.tuple_(
                                        SceNpSessions.user_id, sa.bindparam("uid")
                                    ),
                                ]
                            ),
                        )
                    )
                    .exists()
                ),
            )
        ),
        params,
    )


def update_np_sessions_handle(db: Session, params):
    return db.execute(
        sa.update(SceNpSessions)
        .values(
            {
                "expires_at": (
                    sa.func.now() + sa.cast(sa.literal("6 minutes"), pg.INTERVAL)
                )
            }
        )
        .where(
            sa.and_(
                (SceNpSessions.connection_id == params["cid"]),
                (SceNpSessions.expires_at > sa.func.now()),
            )
        )
        .execution_options(synchronize_session=False)
    )


def select_np_relationships(db: Session, params):
    contacts = sa.union(
        sa.select(SceNpRelationships.recipient.label("id"))
        .select_from(SceNpRelationships)
        .where(SceNpRelationships.sender == sa.bindparam("uid")),
        sa.select(SceNpRelationships.sender)
        .select_from(SceNpRelationships)
        .where(SceNpRelationships.recipient == sa.bindparam("uid")),
    ).subquery("contacts")
    theirs_alias = aliased(SceNpRelationships, name="theirs")
    return db.execute(
        sa.select(
            SceNpAccounts.npid,
            SceNpSessions.connection_id,
            SceNpRelationships.blocked.label("outgoing"),
            theirs_alias.blocked.label("incoming"),
        )
        .select_from(
            sa.join(
                sa.join(
                    sa.join(
                        sa.join(
                            contacts,
                            SceNpAccounts,
                            (SceNpAccounts.user_id == contacts.c.id),
                        ),
                        SceNpRelationships,
                        (
                            sa.tuple_(
                                SceNpRelationships.sender, SceNpRelationships.recipient
                            )
                            == sa.tuple_(sa.bindparam("uid"), contacts.c.id)
                        ),
                        isouter=True,
                    ),
                    theirs_alias,
                    (
                        sa.tuple_(theirs_alias.sender, theirs_alias.recipient)
                        == sa.tuple_(contacts.c.id, sa.bindparam("uid"))
                    ),
                    isouter=True,
                ),
                SceNpSessions,
                sa.and_(
                    (SceNpSessions.user_id == contacts.c.id),
                    (SceNpSessions.expires_at > sa.func.now()),
                ),
                isouter=True,
            )
        )
        .order_by(contacts.c.id),
        params,
    )


def delete_np_sessions_logout(db: Session, params):
    sessions = SceNpSessions.__table__
    accounts = SceNpAccounts.__table__
    return db.execute(
        sa.delete(sessions)
        .where(
            sa.and_(
                (accounts.c.user_id == sessions.c.user_id),
                (sessions.c.connection_id == sa.bindparam("cid")),
            )
        )
        .returning(sessions.c.user_id, accounts.c.npid),
        params,
    )


def select_np_accounts_fits(db: Session, params):
    contacts = sa.union(
        sa.union(
            sa.select(SceNpRelationships.sender.label("id"))
            .select_from(SceNpRelationships)
            .where(SceNpRelationships.recipient == sa.bindparam("uid")),
            sa.select(SceNpRelationships.recipient)
            .select_from(SceNpRelationships)
            .where(SceNpRelationships.sender == sa.bindparam("uid")),
        ),
        sa.select(sa.cast(sa.bindparam("peer"), sa.BigInteger)),
    ).subquery("contacts")
    np_accounts_alias = aliased(SceNpAccounts, name="np_accounts")
    return db.execute(
        sa.select(
            sa.func.count().label("total"),
            (
                sa.func.coalesce(
                    sa.func.sum(
                        sa.func.octet_length(SceNpAccounts.npid) + sa.literal(2)
                    ),
                    sa.literal(0),
                )
                + sa.select(
                    (
                        sa.func.octet_length(np_accounts_alias.online_name)
                        + sa.func.octet_length(np_accounts_alias.avatar_url)
                    )
                    + sa.literal(27)
                )
                .select_from(np_accounts_alias)
                .where(np_accounts_alias.user_id == sa.bindparam("uid"))
                .scalar_subquery()
            ).label("used"),
        ).select_from(
            sa.join(SceNpAccounts, contacts, (contacts.c.id == SceNpAccounts.user_id))
        ),
        params,
    )


def delete_np_relationships(db: Session, params):
    return db.execute(
        sa.delete(SceNpRelationships)
        .where(
            sa.and_(
                (SceNpRelationships.sender == sa.bindparam("uid")),
                (SceNpRelationships.recipient == sa.bindparam("peer")),
                SceNpRelationships.blocked,
            )
        )
        .execution_options(synchronize_session=False),
        params,
    )


def insert_np_relationships(db: Session, params):
    return db.execute(
        pg.insert(SceNpRelationships)
        .values(
            {
                "sender": sa.bindparam("uid"),
                "recipient": sa.bindparam("peer"),
                "blocked": sa.false(),
            }
        )
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_np_accounts_change(db: Session, params):
    return db.execute(
        sa.select(
            SceNpAccounts.user_id, SceNpAccounts.npid, SceNpSessions.connection_id
        )
        .select_from(
            sa.join(
                SceNpAccounts,
                SceNpSessions,
                sa.and_(
                    (SceNpSessions.user_id == SceNpAccounts.user_id),
                    (SceNpSessions.expires_at > sa.func.now()),
                ),
                isouter=True,
            )
        )
        .where(
            sa.or_(
                (SceNpAccounts.user_id == sa.bindparam("uid")),
                (
                    sa.func.lower(SceNpAccounts.npid)
                    == sa.func.lower(sa.bindparam("name"))
                ),
            )
        )
        .order_by(SceNpAccounts.user_id)
        .with_for_update(of=[SceNpAccounts]),
        params,
    )


def select_np_relationships_change(db: Session, params):
    return db.execute(
        sa.select(SceNpRelationships.sender, SceNpRelationships.blocked)
        .select_from(SceNpRelationships)
        .where(
            sa.tuple_(SceNpRelationships.sender, SceNpRelationships.recipient).in_(
                [
                    sa.tuple_(sa.bindparam("uid"), sa.bindparam("peer")),
                    sa.tuple_(sa.bindparam("peer"), sa.bindparam("uid")),
                ]
            )
        ),
        params,
    )


def insert_np_relationships_change(db: Session, params):
    return db.execute(
        pg.insert(SceNpRelationships)
        .values(
            {
                "sender": sa.bindparam("uid"),
                "recipient": sa.bindparam("peer"),
                "blocked": sa.true(),
            }
        )
        .on_conflict_do_nothing()
        .execution_options(dml_strategy="orm"),
        params,
    )


def delete_np_relationships_change(db: Session, params):
    return db.execute(
        sa.delete(SceNpRelationships)
        .where(
            sa.and_(
                sa.tuple_(SceNpRelationships.sender, SceNpRelationships.recipient).in_(
                    [
                        sa.tuple_(sa.bindparam("uid"), sa.bindparam("peer")),
                        sa.tuple_(sa.bindparam("peer"), sa.bindparam("uid")),
                    ]
                ),
                sa.not_(SceNpRelationships.blocked),
            )
        )
        .returning(SceNpRelationships.sender)
        .execution_options(synchronize_session=False),
        params,
    )
