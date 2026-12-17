"""Read Arcade standings from Atlas player statistics or published team snapshots."""

from urllib.parse import urlencode

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import core.contracts.gamespy.arcade_requests as fnt
from backends.protocols.gamespy.partner import allows_title
from backends.protocols.gamespy.presence_connection_manager.tickets import resolve
from core.contracts.gamespy.arcade_results import ArcadeResult
from core.settings import runtime_options

from . import data as storage
from .common import content, number, redirect


def search_form(request: fnt.ArcadeRequest, host: str) -> ArcadeResult:
    if host != "arena.gamespy.com":
        return ArcadeResult(status=404 if host else 400)
    if request.command.size > 65536:
        return ArcadeResult(status=413)
    fields = request.command.search
    term = fields["googlesearchtext"].strip()
    if not term:
        return ArcadeResult(status=400)
    encoded = urlencode(
        {
            "googleSearchText": term,
            "googleSearchIn": fields.get("googlesearchin", "allgames"),
            "page": fields.get("googlesearchpage", "0"),
        }
    )
    return redirect("/search/search_result.aspx?" + encoded)


def sdk(db: Session, request: fnt.ArcadeRequest, host: str) -> ArcadeResult:
    fields = request.command.pairs
    if len(fields) > 2:
        return ArcadeResult(status=400)
    p = dict(fields)
    if len(p) != 2:
        return ArcadeResult(status=400)
    if request.path.lower() == "/ladderstats.sdk" and p.get("action") == "COUNT":
        ladders = [number(p["ladderid"])]
        profile = None
    elif request.path.lower() == "/ladderrank.sdk" and "profileid" in p:
        ladders = [number(item) for item in p["ladderid"].split(",")]
        profile = number(p["profileid"])
        if len(ladders) != 2 or not 1 <= profile < 2**31:
            return ArcadeResult(status=400)
    else:
        return ArcadeResult(status=400)
    if 0 in ladders:
        return ArcadeResult(status=400)
    # Evaluate both ranks against a single snapshot and preserve request order.
    rows = storage.with_arcade_arena_endpoints(
        db, {"ids": ladders, "profile": profile, "host": host}
    )
    by_id = {row.ladder_id: row for row in rows}
    results = []
    for ladder in ladders:
        standing = by_id.get(ladder)
        if not standing or (profile and standing.place is None):
            return ArcadeResult(status=404)
        if standing.matches > 1:
            return ArcadeResult(status=503)
        results.append(str(standing.place if profile else standing.teams))
    return content(
        ",".join(results).encode(), "text/plain; charset=us-ascii", cache="no-store"
    )


def ratings(
    db: Session, request: fnt.ArcadeRequest, host: str, ticket: str
) -> ArcadeResult:
    """The private RA3 endpoint must never fall through to captured pages."""
    enabled = runtime_options.get("UNISPY_ARCADE_RA3_RATINGS", "").strip().lower() in {
        "true",
        "on",
        "1",
    }
    if host != "redalert3services.gamespy.com" or not enabled:
        return ArcadeResult(status=404)
    if request.method not in {"GET", "HEAD"}:
        return ArcadeResult(status=405)
    if not ticket:
        return ArcadeResult(status=400)
    try:
        pid = resolve(ticket, db)
    except SQLAlchemyError:
        return ArcadeResult(status=503)
    if not pid or not allows_title(db, pid, "redalert3pc"):
        return ArcadeResult(status=401)
    if not storage.select_profiles(db, {"profile": pid}):
        return ArcadeResult(status=401)
    titles = storage.select_games(db).all()
    if len(titles) != 1:
        return ArcadeResult(status=503)
    rows = storage.select_atlas_statistics(db, {"game": titles[0], "pid": pid})
    results = {row.category: (row.place, row.rating) for row in rows}
    entries = []
    for ladder, key in [(58938, "Ranked_1v1"), (58940, "Ranked_2v2")]:
        rank, rating = results.get(key, (-1, -1))
        entries.append(f"{ladder},-1,{rank},{rating}")
    return content(
        ",".join(entries).encode(), "text/plain; charset=utf-8", cache="no-store"
    )
