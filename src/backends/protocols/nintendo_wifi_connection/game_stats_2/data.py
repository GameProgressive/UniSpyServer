"""PostgreSQL storage for the DWC GameStats2 service."""

import hmac
from collections.abc import Iterator

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.protocols.nintendo_wifi_connection import (
    DwcGamestats2Bans,
    DwcGamestats2Challenges,
    DwcGamestats2Rankings,
    DwcGamestats2Titles,
)
from core.contracts.nintendo_wifi_connection.rankings import (
    UINT32_MAX,
    Mode,
    Query,
    Ranking,
    TitleKey,
    Upload,
)


def lookup(db: Session, title: str) -> TitleKey | None:
    key = db.scalar(
        sa.select(DwcGamestats2Titles.ranking_key)
        .select_from(DwcGamestats2Titles)
        .where(
            sa.and_(
                (
                    sa.func.lower(DwcGamestats2Titles.gamename)
                    == sa.bindparam("title", type_=sa.Text)
                ),
                DwcGamestats2Titles.enabled,
            )
        ),
        {"title": title},
    )
    return TitleKey.parse(key) if key is not None else None


def issue(
    db: Session, title: str, endpoint: str, pid: int, digest: str, now: int, ttl: int
) -> bool:
    # Serialize issuers at the capacity boundary without blocking consumers.
    db.execute(
        sa.select(
            sa.func.pg_advisory_xact_lock(
                sa.func.hashtext(sa.literal("dwc.gamestats2_challenges"))
            )
        )
    )
    db.execute(
        sa.delete(DwcGamestats2Challenges)
        .where(DwcGamestats2Challenges.expires_at < sa.bindparam("now"))
        .execution_options(synchronize_session=False),
        {"now": now},
    )
    incoming = pg.insert(DwcGamestats2Challenges).from_select(
        ["title", "endpoint", "pid", "expected_hash", "expires_at"],
        sa.select(
            sa.bindparam("title", type_=sa.Text),
            sa.bindparam("endpoint", type_=sa.Text),
            sa.bindparam("pid"),
            sa.bindparam("digest"),
            sa.bindparam("expiry"),
        ).where(
            sa.or_(
                (
                    sa.select(sa.func.count())
                    .select_from(DwcGamestats2Challenges)
                    .scalar_subquery()
                    < sa.literal(16384)
                ),
                sa.select(sa.literal(1))
                .select_from(DwcGamestats2Challenges)
                .where(
                    sa.and_(
                        (
                            DwcGamestats2Challenges.title
                            == sa.bindparam("title", type_=sa.Text)
                        ),
                        (
                            DwcGamestats2Challenges.endpoint
                            == sa.bindparam("endpoint", type_=sa.Text)
                        ),
                        (DwcGamestats2Challenges.pid == sa.bindparam("pid")),
                    )
                )
                .exists(),
            )
        ),
        include_defaults=False,
    )
    return (
        db.scalar(
            incoming.on_conflict_do_update(
                index_elements=["title", "endpoint", "pid"],
                set_={
                    "expected_hash": incoming.excluded.expected_hash,
                    "expires_at": incoming.excluded.expires_at,
                },
            )
            .returning(sa.true())
            .execution_options(dml_strategy="orm"),
            {
                "title": title,
                "endpoint": endpoint,
                "pid": pid,
                "digest": digest,
                "expiry": now + ttl,
            },
        )
        is True
    )


def consume(
    db: Session, title: str, endpoint: str, pid: int, digest: str, now: int
) -> bool:
    # Failed proofs consume the challenge as well. Only one concurrent DELETE
    # can return the row, even when the clients reach different workers.
    row = db.execute(
        sa.delete(DwcGamestats2Challenges)
        .where(
            sa.and_(
                (DwcGamestats2Challenges.title == sa.bindparam("title", type_=sa.Text)),
                (
                    DwcGamestats2Challenges.endpoint
                    == sa.bindparam("endpoint", type_=sa.Text)
                ),
                (DwcGamestats2Challenges.pid == sa.bindparam("pid")),
            )
        )
        .returning(
            DwcGamestats2Challenges.expected_hash, DwcGamestats2Challenges.expires_at
        )
        .execution_options(synchronize_session=False),
        {"title": title, "endpoint": endpoint, "pid": pid},
    ).first()
    return bool(
        row is not None
        and row.expires_at >= now
        and hmac.compare_digest(row.expected_hash.encode(), digest.lower().encode())
    )


def banned(db: Session, title: str, pid: int, region: int) -> bool:
    return bool(
        db.scalar(
            sa.select(
                sa.select(sa.literal(1))
                .select_from(DwcGamestats2Bans)
                .where(
                    sa.and_(
                        (
                            DwcGamestats2Bans.title
                            == sa.bindparam("title", type_=sa.Text)
                        ),
                        (DwcGamestats2Bans.pid == sa.bindparam("pid")),
                        (
                            DwcGamestats2Bans.region_mask.op("&")(
                                sa.bindparam("region")
                            )
                            != sa.literal(0)
                        ),
                    )
                )
                .exists()
            ),
            {"title": title, "pid": pid, "region": region},
        )
    )


def upload(db: Session, title: str, pid: int, score: Upload, now: int) -> None:
    incoming = pg.insert(DwcGamestats2Rankings).values(
        {
            "title": sa.bindparam("title", type_=sa.Text),
            "pid": sa.bindparam("pid"),
            "category": sa.bindparam("category"),
            "region": sa.bindparam("region"),
            "score": sa.bindparam("score"),
            "data": sa.bindparam("data"),
            "updated_at": sa.bindparam("now"),
        }
    )
    db.execute(
        incoming.on_conflict_do_update(
            index_elements=["title", "pid", "category"],
            set_={
                "region": incoming.excluded.region,
                "score": incoming.excluded.score,
                "data": incoming.excluded.data,
                "updated_at": incoming.excluded.updated_at,
            },
        ).execution_options(dml_strategy="orm"),
        {"title": title, "pid": pid, "now": now, **score._asdict()},
    )


# Query totals, own placement and the limited result set in a single snapshot.
# Exclude payloads from the ranking sort. A player's own score stays visible
# outside the time window and determines the center of the near modes.
mine_cte = sa.select(
    sa.cast(
        sa.func.coalesce(
            sa.select(DwcGamestats2Rankings.score)
            .select_from(DwcGamestats2Rankings)
            .where(
                sa.and_(
                    (
                        DwcGamestats2Rankings.title
                        == sa.bindparam("title", type_=sa.Text)
                    ),
                    (DwcGamestats2Rankings.category == sa.bindparam("category")),
                    (DwcGamestats2Rankings.pid == sa.bindparam("pid")),
                    (
                        DwcGamestats2Rankings.region.op("&")(sa.bindparam("region"))
                        != sa.literal(0)
                    ),
                )
            )
            .scalar_subquery(),
            sa.literal(0),
        ),
        sa.BigInteger,
    ).label("own_score")
).cte("mine")
visible_cte = (
    sa.select(DwcGamestats2Rankings.pid, DwcGamestats2Rankings.score)
    .select_from(DwcGamestats2Rankings)
    .where(
        sa.and_(
            (DwcGamestats2Rankings.title == sa.bindparam("title", type_=sa.Text)),
            (DwcGamestats2Rankings.category == sa.bindparam("category")),
            (
                DwcGamestats2Rankings.region.op("&")(sa.bindparam("region"))
                != sa.literal(0)
            ),
            (DwcGamestats2Rankings.updated_at >= sa.bindparam("since")),
            sa.not_(
                sa.select(sa.literal(1))
                .select_from(DwcGamestats2Bans)
                .where(
                    sa.and_(
                        (DwcGamestats2Bans.title == DwcGamestats2Rankings.title),
                        (DwcGamestats2Bans.pid == DwcGamestats2Rankings.pid),
                        (
                            DwcGamestats2Bans.region_mask.op("&")(
                                DwcGamestats2Rankings.region
                            )
                            != sa.literal(0)
                        ),
                    )
                )
                .exists()
            ),
        )
    )
    .cte("visible")
)
candidates_cte = (
    sa.select(visible_cte.c.pid, visible_cte.c.score, mine_cte.c.own_score)
    .select_from(sa.join(visible_cte, mine_cte, sa.true()))
    .where(
        sa.case(
            (
                sa.bindparam("mode", type_=sa.Integer) == 2,
                (visible_cte.c.pid != sa.bindparam("pid")),
            ),
            (
                sa.bindparam("mode", type_=sa.Integer) == 3,
                (
                    visible_cte.c.pid
                    == sa.any_(
                        sa.cast(sa.bindparam("friends"), sa.ARRAY(sa.BigInteger))
                    )
                ),
            ),
            (
                sa.bindparam("mode", type_=sa.Integer) == 4,
                sa.and_(
                    (visible_cte.c.pid != sa.bindparam("pid")),
                    (visible_cte.c.score >= mine_cte.c.own_score),
                ),
            ),
            (
                sa.bindparam("mode", type_=sa.Integer) == 5,
                sa.and_(
                    (visible_cte.c.pid != sa.bindparam("pid")),
                    (visible_cte.c.score <= mine_cte.c.own_score),
                ),
            ),
            else_=sa.true(),
        )
    )
    .cte("candidates")
)
selected_cte = (
    sa.select(candidates_cte.c.pid)
    .select_from(candidates_cte)
    .order_by(
        sa.case(
            (
                (sa.bindparam("mode", type_=sa.Integer) == sa.literal(2)),
                sa.func.abs(candidates_cte.c.score - candidates_cte.c.own_score),
            ),
            (
                (sa.bindparam("mode", type_=sa.Integer) == sa.literal(4)),
                candidates_cte.c.score,
            ),
            (
                sa.or_(
                    (sa.bindparam("mode", type_=sa.Integer) == sa.literal(5)),
                    sa.bindparam("descending"),
                ),
                (-sa.cast(candidates_cte.c.score, sa.BigInteger)),
            ),
            else_=candidates_cte.c.score,
        ),
        candidates_cte.c.pid,
    )
    .limit(sa.bindparam("row_limit"))
    .cte("selected")
)
summary_cte = sa.select(
    sa.select(sa.func.count())
    .select_from(candidates_cte)
    .scalar_subquery()
    .label("total"),
    sa.select(sa.literal(1) + sa.func.count())
    .select_from(sa.join(visible_cte, mine_cte, sa.true()))
    .where(
        sa.case(
            (sa.bindparam("descending"), (visible_cte.c.score > mine_cte.c.own_score)),
            else_=(visible_cte.c.score < mine_cte.c.own_score),
        )
    )
    .scalar_subquery()
    .label("placement"),
).cte("summary")
requested_cte = sa.union_all(
    sa.select(
        sa.cast(sa.bindparam("pid"), sa.BigInteger).label("pid"), sa.true().label("own")
    ).where(sa.bindparam("mode", type_=sa.Integer) != sa.literal(1)),
    sa.select(selected_cte.c.pid, sa.false().label("own")).select_from(selected_cte),
).cte("requested")
_READ = (
    sa.select(
        summary_cte.c.total,
        summary_cte.c.placement,
        requested_cte.c.own,
        DwcGamestats2Rankings.pid,
        DwcGamestats2Rankings.region,
        DwcGamestats2Rankings.score,
        DwcGamestats2Rankings.data,
        DwcGamestats2Rankings.updated_at,
    )
    .select_from(
        sa.join(
            sa.join(summary_cte, requested_cte, sa.true(), isouter=True),
            DwcGamestats2Rankings,
            sa.and_(
                (DwcGamestats2Rankings.title == sa.bindparam("title", type_=sa.Text)),
                (DwcGamestats2Rankings.category == sa.bindparam("category")),
                (DwcGamestats2Rankings.pid == requested_cte.c.pid),
                (
                    DwcGamestats2Rankings.region.op("&")(sa.bindparam("region"))
                    != sa.literal(0)
                ),
            ),
            isouter=True,
        )
    )
    .order_by(
        requested_cte.c.own.desc(),
        sa.case(
            (
                sa.bindparam("descending"),
                (-sa.cast(DwcGamestats2Rankings.score, sa.BigInteger)),
            ),
            else_=DwcGamestats2Rankings.score,
        ),
        DwcGamestats2Rankings.pid,
    )
)


def read(
    db: Session, title: str, pid: int, query: Query, now: int
) -> tuple[int, list[Ranking]]:
    rows = db.execute(
        _READ,
        {
            "title": title,
            "pid": pid,
            "category": query.category,
            "region": query.region,
            "mode": int(query.mode),
            "friends": query.friends,
            "descending": query.descending,
            "row_limit": query.limit if query.mode == Mode.TOP else query.limit - 1,
            "since": now - 60 * query.since_minutes if query.since_minutes else 0,
        },
    ).all()
    result = []
    for row in rows:
        if row.pid is not None:
            result.append(
                Ranking(
                    row.placement if row.own else 0,
                    row.pid,
                    row.score,
                    row.region,
                    row.updated_at,
                    bytes(row.data),
                )
            )
        elif row.own and query.mode != Mode.ORDER:
            # Near and friends replies must start with the requester even if
            # that profile has never uploaded a score.
            result.append(Ranking(1, pid, 0, UINT32_MAX, now, b""))
    return rows[0].total, result


def export(
    db: Session,
    title: str,
    descending: bool,
    region: int,
    pid: int | None,
    category: int | None,
    limit: int,
    since: int,
) -> Iterator[tuple[int, Ranking]]:
    rows = db.execute(
        sa.select(
            DwcGamestats2Rankings.pid,
            DwcGamestats2Rankings.category,
            DwcGamestats2Rankings.region,
            DwcGamestats2Rankings.updated_at,
            DwcGamestats2Rankings.score,
            DwcGamestats2Rankings.data,
        )
        .select_from(DwcGamestats2Rankings)
        .where(
            sa.and_(
                (DwcGamestats2Rankings.title == sa.bindparam("title", type_=sa.Text)),
                (
                    DwcGamestats2Rankings.region.op("&")(sa.bindparam("region"))
                    != sa.literal(0)
                ),
                sa.or_(
                    sa.cast(sa.bindparam("pid"), sa.BigInteger).is_(None),
                    (DwcGamestats2Rankings.pid == sa.bindparam("pid")),
                ),
                sa.or_(
                    sa.cast(sa.bindparam("category"), sa.Integer).is_(None),
                    (DwcGamestats2Rankings.category == sa.bindparam("category")),
                ),
                (DwcGamestats2Rankings.updated_at >= sa.bindparam("since")),
                sa.not_(
                    sa.select(sa.literal(1))
                    .select_from(DwcGamestats2Bans)
                    .where(
                        sa.and_(
                            (DwcGamestats2Bans.title == DwcGamestats2Rankings.title),
                            (DwcGamestats2Bans.pid == DwcGamestats2Rankings.pid),
                            (
                                DwcGamestats2Bans.region_mask.op("&")(
                                    DwcGamestats2Rankings.region
                                )
                                != sa.literal(0)
                            ),
                        )
                    )
                    .exists()
                ),
            )
        )
        .order_by(
            sa.case(
                (
                    sa.bindparam("descending"),
                    (-sa.cast(DwcGamestats2Rankings.score, sa.BigInteger)),
                ),
                else_=DwcGamestats2Rankings.score,
            ),
            DwcGamestats2Rankings.pid,
            DwcGamestats2Rankings.category,
        )
        .limit(sa.bindparam("limit")),
        {
            "title": title,
            "descending": descending,
            "region": region,
            "pid": pid,
            "category": category,
            "since": since,
            "limit": limit,
        },
    )
    for row in rows:
        yield (
            row.category,
            Ranking(0, row.pid, row.score, row.region, row.updated_at, bytes(row.data)),
        )
