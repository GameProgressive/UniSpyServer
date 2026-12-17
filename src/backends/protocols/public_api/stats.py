"""Read existing GameSpy, EA and DWC records without copying player data."""

import math
from datetime import UTC, datetime

import sqlalchemy as sa
from sqlalchemy.orm import Session

from backends.library.database.atlas import AtlasStatistic
from backends.library.database.gamespy import Profiles, Users
from backends.library.database.protocols.nintendo_wifi_connection import (
    DwcMkwActive,
    DwcMkwLocalizations,
)
from backends.library.database.protocols.public_api import (
    PublicApiGames,
    PublicApiServers,
)


def countries(db: Session, online: bool):
    from backends.library.database.protocols.electronic_arts import (
        EaFeslAccounts,
        EaFeslSessions,
    )

    base = (
        sa.select(Profiles.extra_info["country"].astext.label("code"))
        .join(Users, Users.id == Profiles.user_id)
        .where(~Users.deleted, ~Users.banned)
    )
    if online:
        active = (
            sa.select(EaFeslSessions.user_id)
            .where(
                EaFeslSessions.user_id == EaFeslAccounts.user_id,
                EaFeslSessions.expires_at > sa.func.now(),
            )
            .exists()
        )
        base = base.where(sa.cast(Profiles.status, sa.Integer) != 0).union_all(
            sa.select(EaFeslAccounts.country).where(active)
        )
    people = base.subquery()
    region = sa.case(
        (people.c.code.regexp_match("^[A-Za-z]{2}$"), sa.func.upper(people.c.code)),
        else_="??",
    ).label("region")
    count = sa.func.count().label("n")
    rows = db.execute(
        sa.select(region, count).group_by(region).order_by(count.desc(), region)
    )
    counts = {r.region: r.n for r in rows}
    total = sum(counts.values())
    if online:
        unknown = counts.pop("??", 0)
        return {"countries": counts, "unknown": unknown, "total": total}
    return {
        "regions": [
            {"code": code, "name": code, "registered": n, "share": n / total}
            for code, n in counts.items()
        ],
        "totalRegistered": total,
    }


def overview(db: Session):
    row = db.execute(
        sa.select(
            sa.select(sa.func.count()).select_from(PublicApiServers).scalar_subquery(),
            sa.select(sa.func.count())
            .select_from(Users)
            .where(sa.not_(sa.or_(Users.deleted, Users.banned)))
            .scalar_subquery(),
            sa.select(sa.func.count()).select_from(PublicApiGames).scalar_subquery(),
        )
    ).one()
    return {
        "gameServersOnline": row[0],
        "playersOnline": countries(db, True)["total"],
        "registeredUsers": row[1],
        "supportedGames": row[2],
    }


def competitions(db: Session, now: datetime):
    rows = db.execute(
        sa.select(
            DwcMkwActive.game_id,
            DwcMkwActive.event_id,
            DwcMkwActive.region,
            DwcMkwActive.active_from,
            DwcMkwActive.active_until,
            DwcMkwLocalizations.details.op("->>", return_type=sa.Text)(
                sa.literal("title")
            ).label("title"),
        )
        .select_from(
            sa.join(
                DwcMkwActive,
                DwcMkwLocalizations,
                sa.and_(
                    DwcMkwActive.game_id == DwcMkwLocalizations.game_id,
                    DwcMkwActive.competition_id == DwcMkwLocalizations.competition_id,
                    DwcMkwActive.region == DwcMkwLocalizations.region,
                    DwcMkwActive.language == DwcMkwLocalizations.language,
                ),
            )
        )
        .distinct(DwcMkwActive.game_id, DwcMkwActive.event_id, DwcMkwActive.region)
        .order_by(
            DwcMkwActive.game_id,
            DwcMkwActive.event_id,
            DwcMkwActive.region,
            (sa.func.lower(DwcMkwActive.language) == sa.literal("en")).desc(),
            DwcMkwActive.language,
        )
    )
    result = []
    for r in rows:
        start = datetime.fromtimestamp(r.active_from, UTC)
        end = datetime.fromtimestamp(r.active_until, UTC) if r.active_until else None
        result.append(
            {
                "id": f"mkw-{r.game_id}-{r.event_id}-{r.region}",
                "name": r.title or "Mario Kart Wii",
                "gameSlug": "mario-kart-wii",
                "gameTitle": "Mario Kart Wii",
                "region": r.region,
                "startsAt": start,
                "endsAt": end,
                "status": "upcoming"
                if start > now
                else "ended"
                if end and end <= now
                else "active",
                "startsInDays": math.ceil((start - now).total_seconds() / 86400),
                "lengthDays": math.ceil((end - start).total_seconds() / 86400)
                if end
                else 0,
            }
        )
    return {"competitions": result}


def leaderboard(db: Session, slug: str, player: str | None, query: dict[str, str]):
    game = db.execute(
        sa.select(PublicApiGames.game_id, PublicApiGames.title, AtlasStatistic.category)
        .select_from(
            sa.join(
                PublicApiGames,
                AtlasStatistic,
                PublicApiGames.game_id == AtlasStatistic.game_id,
            )
        )
        .where(
            sa.and_(
                (PublicApiGames.slug == sa.bindparam("slug")),
                (AtlasStatistic.scope == sa.literal("Player")),
                AtlasStatistic.category.in_(
                    [
                        sa.literal("Ranked_1v1"),
                        sa.literal("Overall"),
                        sa.literal("Ranked_2v2"),
                    ]
                ),
            )
        )
        .order_by(
            sa.case(
                (AtlasStatistic.category == "Ranked_1v1", sa.literal(0)),
                (AtlasStatistic.category == "Overall", sa.literal(1)),
                else_=sa.literal(2),
            )
        )
        .limit(sa.literal(1)),
        {"slug": slug},
    ).first()
    if not game:
        return None
    params = {"game": game.game_id, "category": game.category}
    board = {
        "gameSlug": slug,
        "gameTitle": game.title,
        "metricLabel": "Rating",
        "secondaryLabel": "Wins",
    }

    def entry(r):
        return {
            "playerId": str(r.owner_id),
            "name": r.nick,
            "region": r.region,
            "rank": r.rank,
            "metric": r.rating,
            "secondary": r.wins,
            "lastSeenDays": r.seen,
        }

    latest_cte = (
        sa.select(
            AtlasStatistic.owner_id,
            AtlasStatistic.rating,
            AtlasStatistic.wins,
            AtlasStatistic.played,
            Profiles.nick,
            sa.case(
                (
                    Profiles.extra_info.op("->>", return_type=sa.Text)(
                        sa.literal("country")
                    ).op("~")(sa.literal("^[A-Za-z]{2}$")),
                    sa.func.upper(
                        Profiles.extra_info.op("->>", return_type=sa.Text)(
                            sa.literal("country")
                        )
                    ),
                ),
                else_=sa.literal(""),
            ).label("region"),
            sa.func.greatest(
                sa.literal(0),
                (sa.func.current_date() - sa.cast(Users.created_date, sa.Date)),
            ).label("joined"),
            sa.func.greatest(
                sa.literal(0),
                (sa.func.current_date() - sa.cast(Users.last_online, sa.Date)),
            ).label("seen"),
        )
        .select_from(
            sa.join(
                sa.join(
                    AtlasStatistic, Profiles, (Profiles.id == AtlasStatistic.owner_id)
                ),
                Users,
                (Users.id == Profiles.user_id),
            )
        )
        .distinct(AtlasStatistic.owner_id)
        .where(
            sa.and_(
                (AtlasStatistic.scope == sa.literal("Player")),
                (AtlasStatistic.game_id == sa.bindparam("game")),
                (AtlasStatistic.category == sa.bindparam("category")),
                sa.not_(sa.or_(Users.banned, Users.deleted)),
            )
        )
        .order_by(AtlasStatistic.owner_id, AtlasStatistic.version.desc())
        .cte("latest")
    )
    ranked_cte = (
        sa.select(
            sa.func.row_number()
            .over(
                order_by=[
                    latest_cte.c.rating.desc(),
                    latest_cte.c.wins.desc(),
                    latest_cte.c.owner_id,
                ]
            )
            .label("rank"),
            latest_cte.c.owner_id,
            latest_cte.c.rating,
            latest_cte.c.wins,
            latest_cte.c.played,
            latest_cte.c.nick,
            latest_cte.c.region,
            latest_cte.c.joined,
            latest_cte.c.seen,
        )
        .select_from(latest_cte)
        .cte("ranked")
    )
    if player is not None:
        if not player.isdecimal() or int(player) > 2147483647:
            return None
        r = db.execute(
            sa.select(
                ranked_cte.c.rank,
                ranked_cte.c.owner_id,
                ranked_cte.c.rating,
                ranked_cte.c.wins,
                ranked_cte.c.played,
                ranked_cte.c.nick,
                ranked_cte.c.region,
                ranked_cte.c.joined,
                ranked_cte.c.seen,
            )
            .select_from(ranked_cte)
            .where(ranked_cte.c.owner_id == sa.bindparam("id")),
            {**params, "id": int(player)},
        ).first()
        if r is None:
            return None
        return {
            **board,
            **entry(r),
            "joinedDaysAgo": r.joined,
            "history": [],
            "recentMatches": [],
        }
    page = max(0, min(int(query.get("page", "0")), 2147483647))
    size = max(1, min(int(query.get("page_size", "25")), 100))
    search = query.get("search", "").strip()
    if len(search) > 128:
        raise ValueError
    values = {**params, "search": search, "offset": page * size, "limit": size}
    total = db.scalar(
        sa.select(sa.func.count())
        .select_from(ranked_cte)
        .where(
            sa.func.strpos(
                sa.func.lower(ranked_cte.c.nick),
                sa.func.lower(sa.bindparam("search")),
            )
            > sa.literal(0)
        ),
        values,
    )
    rows = db.execute(
        sa.select(
            ranked_cte.c.rank,
            ranked_cte.c.owner_id,
            ranked_cte.c.rating,
            ranked_cte.c.wins,
            ranked_cte.c.played,
            ranked_cte.c.nick,
            ranked_cte.c.region,
            ranked_cte.c.joined,
            ranked_cte.c.seen,
        )
        .select_from(ranked_cte)
        .where(
            sa.func.strpos(
                sa.func.lower(ranked_cte.c.nick),
                sa.func.lower(sa.bindparam("search")),
            )
            > sa.literal(0)
        )
        .order_by(ranked_cte.c.rank)
        .limit(sa.bindparam("limit"))
        .offset(sa.bindparam("offset")),
        values,
    )
    return {
        **board,
        "entries": [entry(r) for r in rows],
        "page": page,
        "pageSize": size,
        "total": total,
    }
