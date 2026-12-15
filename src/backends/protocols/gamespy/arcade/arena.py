"""Read Arcade standings from Atlas player statistics or published team snapshots."""

import os
from urllib.parse import parse_qsl, urlencode

from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.orm import Session

from backends.protocols.gamespy.partner import allows_title
from backends.protocols.gamespy.presence_connection_manager.tickets import resolve
from core.contracts.gateway import Request, Response

from .common import content, number, query, redirect


def search_form(request: Request, host: str) -> Response:
    if host != "arena.gamespy.com":
        return Response(status=404 if host else 400)
    if len(request.body) > 65536:
        return Response(status=413)
    fields = query(request.body.decode())
    term = fields["googlesearchtext"].strip()
    if not term:
        return Response(status=400)
    encoded = urlencode(
        {
            "googleSearchText": term,
            "googleSearchIn": fields.get("googlesearchin", "allgames"),
            "page": fields.get("googlesearchpage", "0"),
        }
    )
    return redirect("/search/search_result.aspx?" + encoded)


def sdk(db: Session, request: Request, host: str) -> Response:
    fields = parse_qsl(request.query, keep_blank_values=True, max_num_fields=2)
    p = dict(fields)
    if len(p) != 2:
        return Response(status=400)
    if request.path.lower() == "/ladderstats.sdk" and p.get("action") == "COUNT":
        ladders = [number(p["ladderid"])]
        profile = None
    elif request.path.lower() == "/ladderrank.sdk" and "profileid" in p:
        ladders = [number(item) for item in p["ladderid"].split(",")]
        profile = number(p["profileid"])
        if len(ladders) != 2 or not 1 <= profile < 2**31:
            return Response(status=400)
    else:
        return Response(status=400)
    if 0 in ladders:
        return Response(status=400)
    # Evaluate both ranks against a single snapshot and preserve request order.
    rows = db.execute(
        text("""
        WITH targets AS (
            SELECT ladder_id,atlas_game_id,atlas_version,atlas_category FROM gamespy.arcade_arena_endpoints
            JOIN gamespy.arcade_arena_ladders USING (ladder_id)
            WHERE host=:host AND enabled AND ladder_id=ANY(:ids)
        ), standings AS (
            SELECT ladder_id,rank() OVER(PARTITION BY ladder_id ORDER BY rating DESC,wins DESC) AS rank,
                owner_profileid=:profile OR EXISTS (
                    SELECT 1 FROM gamespy.arcade_arena_members m
                    WHERE m.team_id=t.team_id AND m.profileid=:profile
                ) AS member
            FROM gamespy.arcade_arena_teams t JOIN targets USING (ladder_id)
            WHERE atlas_game_id IS NULL
            UNION ALL
            SELECT ladder_id,rank() OVER(PARTITION BY ladder_id ORDER BY rating DESC,wins DESC),
                owner_id=:profile
            FROM targets JOIN gamespy.atlas_statistics ON game_id=atlas_game_id
            AND version=atlas_version AND category=atlas_category AND scope='Player'
        )
        SELECT ladder_id,count(rank) AS teams,min(rank) FILTER (WHERE member) AS place,
               count(rank) FILTER (WHERE member) AS matches
        FROM targets LEFT JOIN standings USING (ladder_id) GROUP BY ladder_id
    """),
        {"ids": ladders, "profile": profile, "host": host},
    )
    by_id = {row.ladder_id: row for row in rows}
    results = []
    for ladder in ladders:
        standing = by_id.get(ladder)
        if not standing or (profile and standing.place is None):
            return Response(status=404)
        if standing.matches > 1:
            return Response(status=503)
        results.append(str(standing.place if profile else standing.teams))
    return content(
        ",".join(results).encode(), "text/plain; charset=us-ascii", cache="no-store"
    )


def ratings(db: Session, request: Request, host: str, ticket: str) -> Response:
    """The private RA3 endpoint must never fall through to captured pages."""
    enabled = os.getenv("UNISPY_ARCADE_RA3_RATINGS", "").strip().lower() in {
        "true",
        "on",
        "1",
    }
    if host != "redalert3services.gamespy.com" or not enabled:
        return Response(status=404)
    if request.method not in {"GET", "HEAD"}:
        return Response(status=405)
    if not ticket:
        return Response(status=400)
    try:
        pid = resolve(ticket)
    except RedisError:
        return Response(status=503)
    if not pid or not allows_title(db, pid, "redalert3pc"):
        return Response(status=401)
    if not db.scalar(
        text("""
        SELECT 1 FROM gamespy.profiles p JOIN gamespy.users u ON p.user_id=u.id
        WHERE p.id=:profile AND NOT u.deleted AND NOT u.banned
    """),
        {"profile": pid},
    ):
        return Response(status=401)
    titles = db.scalars(
        text("""
        SELECT game_id FROM gamespy.games WHERE game_name='redalert3pc' AND NOT disabled LIMIT 2
    """)
    ).all()
    if len(titles) != 1:
        return Response(status=503)
    rows = db.execute(
        text("""
        SELECT category,rating,place FROM (
            SELECT category,owner_id,rating,
                   rank() OVER(PARTITION BY category ORDER BY rating DESC,wins DESC) AS place
            FROM gamespy.atlas_statistics
            WHERE game_id=:game AND version=5 AND scope='Player'
              AND category IN ('Ranked_1v1','Ranked_2v2')
        ) AS ranked WHERE owner_id=:pid
    """),
        {"game": titles[0], "pid": pid},
    )
    results = {row.category: (row.place, row.rating) for row in rows}
    entries = []
    for ladder, key in [(58938, "Ranked_1v1"), (58940, "Ranked_2v2")]:
        rank, rating = results.get(key, (-1, -1))
        entries.append(f"{ladder},-1,{rank},{rating}")
    return content(
        ",".join(entries).encode(), "text/plain; charset=utf-8", cache="no-store"
    )
