"""Read existing GameSpy, EA and DWC records without copying player data."""

import math
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.orm import Session


def countries(db: Session, online: bool):
    base = """SELECT p.extra_info->>'country' AS code FROM gamespy.profiles p
        JOIN gamespy.users u ON p.user_id=u.id WHERE NOT (u.deleted OR u.banned)"""
    if online:
        base += """ AND p.status<>0 UNION ALL SELECT country FROM ea.fesl_accounts a
            WHERE EXISTS (SELECT 1 FROM ea.fesl_sessions s WHERE s.user_id=a.user_id AND s.expires_at>now())"""
    rows = db.execute(
        text(
            """SELECT CASE WHEN code ~ '^[A-Za-z]{2}$' THEN upper(code) ELSE '??' END AS region, count(*) AS n
          FROM ("""
            + base
            + """) r GROUP BY 1 ORDER BY n DESC,region"""
        )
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
        text("""SELECT (SELECT count(*) FROM public_api.servers),
        (SELECT count(*) FROM gamespy.users WHERE NOT (deleted OR banned)),
        (SELECT count(*) FROM public_api.games)""")
    ).one()
    return {
        "gameServersOnline": row[0],
        "playersOnline": countries(db, True)["total"],
        "registeredUsers": row[1],
        "supportedGames": row[2],
    }


def competitions(db: Session, now: datetime):
    rows = db.execute(
        text("""SELECT DISTINCT ON (game_id,event_id,region) game_id,event_id,region,active_from,active_until,
        details->>'title' AS title FROM dwc.mkw_active JOIN dwc.mkw_localizations
        USING (game_id, competition_id, region, language)
        ORDER BY game_id,event_id,region,(lower(language)='en') DESC, language""")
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


_RANKED = """
WITH latest AS (
    SELECT DISTINCT ON (a.owner_id) a.owner_id,a.rating,a.wins,a.played,p.nick,
        CASE WHEN p.extra_info->>'country' ~ '^[A-Za-z]{2}$' THEN upper(p.extra_info->>'country') ELSE '' END AS region,
        greatest(0,current_date-u.created_date::date) AS joined,greatest(0,current_date-u.last_online::date) AS seen
    FROM gamespy.atlas_statistics a JOIN gamespy.profiles p ON p.id=a.owner_id
    JOIN gamespy.users u ON u.id=p.user_id
    WHERE a.scope='Player' AND a.game_id=:game AND a.category=:category AND NOT (u.banned OR u.deleted)
    ORDER BY a.owner_id, a.version DESC
), ranked AS (
    SELECT row_number() OVER (ORDER BY rating DESC,wins DESC,owner_id) AS rank,* FROM latest
)
"""


def leaderboard(db: Session, slug: str, player: str | None, query: dict[str, str]):
    game = db.execute(
        text("""SELECT g.game_id,g.title,a.category FROM public_api.games g
        JOIN gamespy.atlas_statistics a USING(game_id)
        WHERE g.slug=:slug AND a.scope='Player' AND a.category IN ('Ranked_1v1','Overall','Ranked_2v2')
        ORDER BY CASE a.category WHEN 'Ranked_1v1' THEN 0 WHEN 'Overall' THEN 1 ELSE 2 END LIMIT 1"""),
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

    if player is not None:
        if not player.isdecimal() or int(player) > 2147483647:
            return None
        r = db.execute(
            text(_RANKED + " SELECT * FROM ranked WHERE owner_id=:id"),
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
    filtered = " FROM ranked WHERE strpos(lower(nick), lower(:search)) > 0"
    values = {**params, "search": search, "offset": page * size, "limit": size}
    total = db.scalar(text(_RANKED + " SELECT count(*)" + filtered), values)
    rows = db.execute(
        text(
            _RANKED
            + " SELECT *"
            + filtered
            + " ORDER BY rank LIMIT :limit OFFSET :offset"
        ),
        values,
    )
    return {
        **board,
        "entries": [entry(r) for r in rows],
        "page": page,
        "pageSize": size,
        "total": total,
    }
