import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.gamespy import Users
from backends.library.database.protocols.gamespy import (
    GamespyAccountWebLimits,
    GamespyAccountWebPages,
    GamespyAccountWebQueue,
    GamespyAccountWebReminders,
)


def select_account_web_pages(db: Session, params):
    return db.scalar(
        sa.select(GamespyAccountWebPages.body)
        .select_from(GamespyAccountWebPages)
        .where(GamespyAccountWebPages.path == sa.bindparam("path")),
        params,
    )


def delete_account_web_limits(db: Session):
    return db.execute(
        sa.delete(GamespyAccountWebLimits)
        .where(
            GamespyAccountWebLimits.window_start
            < (sa.func.now() - sa.cast(sa.literal("1 minute"), pg.INTERVAL))
        )
        .execution_options(synchronize_session=False)
    )


def insert_account_web_limits(db: Session, params):
    incoming = pg.insert(GamespyAccountWebLimits).values({"client": sa.bindparam("ip")})
    return db.scalar(
        incoming.on_conflict_do_update(
            index_elements=["client"],
            set_={
                "requests": sa.case(
                    (
                        (
                            GamespyAccountWebLimits.window_start
                            <= (
                                incoming.excluded.window_start
                                - sa.cast(sa.literal("1 second"), pg.INTERVAL)
                            )
                        ),
                        sa.literal(1),
                    ),
                    else_=(GamespyAccountWebLimits.requests + sa.literal(1)),
                ),
                "window_start": sa.case(
                    (
                        (
                            GamespyAccountWebLimits.window_start
                            <= (
                                incoming.excluded.window_start
                                - sa.cast(sa.literal("1 second"), pg.INTERVAL)
                            )
                        ),
                        incoming.excluded.window_start,
                    ),
                    else_=GamespyAccountWebLimits.window_start,
                ),
            },
        )
        .returning(GamespyAccountWebLimits.requests)
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_users(db: Session, params):
    return db.scalar(
        sa.select(Users.id)
        .select_from(Users)
        .where(
            sa.and_(
                (Users.email == sa.bindparam("email")),
                sa.not_(Users.deleted),
                sa.not_(Users.banned),
                (Users.account_grant != sa.literal("")),
            )
        ),
        params,
    )


def with_account_web_reminders(db: Session, params):
    incoming = pg.insert(GamespyAccountWebReminders).values(
        {
            "user_id": sa.bindparam("user"),
            "next_allowed_at": (
                sa.func.clock_timestamp()
                + sa.func.make_interval(0, 0, 0, 0, 0, 0, sa.bindparam("seconds"))
            ),
        }
    )
    claimed_cte = (
        incoming.on_conflict_do_update(
            index_elements=["user_id"],
            set_={"next_allowed_at": incoming.excluded.next_allowed_at},
            where=(
                GamespyAccountWebReminders.next_allowed_at <= sa.func.clock_timestamp()
            ),
        )
        .returning(GamespyAccountWebReminders.user_id)
        .execution_options(dml_strategy="orm")
        .cte("claimed")
    )
    return db.scalar(
        pg.insert(GamespyAccountWebQueue)
        .from_select(
            ["user_id"],
            sa.select(claimed_cte.c.user_id).select_from(claimed_cte),
            include_defaults=False,
        )
        .returning(GamespyAccountWebQueue.request_id)
        .execution_options(dml_strategy="orm"),
        params,
    )
