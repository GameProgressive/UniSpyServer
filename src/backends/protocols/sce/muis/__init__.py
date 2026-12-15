"""Medius Universe Information Server."""

import hmac
import json
import os
import re
from urllib.parse import parse_qsl, unquote

from sqlalchemy import text
from sqlalchemy.engine import Row
from sqlalchemy.orm import Session

from backends.protocols.sce.medius import process
from backends.protocols.sce.muis.catalog import announcements, handle_app, world_status
from core.contracts.gateway import Request, Response

_COLUMNS = {10684: "uya_stats", 10724: "killzone_stats", 10444: "killzone_stats"}


def _json(data: object) -> Response:
    return Response(
        body=json.dumps(data, separators=(",", ":")).encode(),
        headers={"content-type": "application/json"},
    )


def _one(row: Row | None) -> Response:
    return _json(row._asdict()) if row else Response(status=404)


def _uint(value: str, limit: int = 2**31 - 1) -> int:
    if not value.isascii() or not value.isdecimal() or int(value) > limit:
        raise ValueError("Out of range")
    return int(value)


def _stats(
    db: Session, request: Request, account: int, query: dict[str, str]
) -> Response:
    if request.method == "POST":
        if len(request.body) > 64 * 1024:
            return Response(status=413)
        data = json.loads(request.body)
        if not isinstance(data, dict):
            return Response(status=400)
        app = data.get("app_id")
        stats = data.get("wide_stats")
        if (
            type(app) is not int
            or app not in _COLUMNS
            or not isinstance(stats, list)
            or any(type(x) is not int or not -(2**31) <= x < 2**31 for x in stats)
        ):
            return Response(status=400)
        column = _COLUMNS[app]
        row = db.scalar(
            text(f"""INSERT INTO sce.muis_player_stats(accountid,{column},updated_at)
            SELECT accountid,:stats,extract(epoch from now())::bigint FROM sce.mas_accounts WHERE accountid=:id
            ON CONFLICT(accountid) DO UPDATE SET {column}=excluded.{column},updated_at=excluded.updated_at
            RETURNING accountid"""),
            {"id": account, "stats": stats},
        )
        return Response(status=204 if row else 404)
    app = _uint(query["app_id"])
    if app not in _COLUMNS:
        return Response(status=404)
    stats = db.scalar(
        text(f"SELECT {_COLUMNS[app]} FROM sce.muis_player_stats WHERE accountid=:id"),
        {"id": account},
    )
    if stats is None:
        return Response(status=404)
    return _json({"accountid": account, "app_id": app, "wide_stats": stats})


def _ranking(db: Session, query: dict[str, str], around: str | None) -> Response:
    app = _uint(query["app_id"])
    index = _uint(query["stat_index"], 2**31 - 2)
    column = _COLUMNS.get(app)
    if not column:
        return Response(status=404 if around else 400)
    account = _uint(around) if around else None
    size = 10 if around else _uint(query.get("size", "10"), 1000)
    start = 1 if around else _uint(query.get("start", "1"))
    # Keep total and rank bounds in the same snapshot, even for an empty page.
    rows = db.execute(
        text(f"""
        WITH ranked AS (
            SELECT accountid,username AS account_name,({column})[:idx] AS stat_value,
                row_number() OVER (ORDER BY ({column})[:idx] DESC,accountid) AS rank
            FROM sce.muis_player_stats JOIN sce.mas_accounts USING(accountid)
            WHERE array_length({column},1)>=:idx
        ), bounds AS (
            SELECT count(*) AS total,
                CASE WHEN CAST(:account AS integer) IS NULL THEN :start
                    ELSE (SELECT greatest(rank-4,1) FROM ranked WHERE accountid=:account)
                END AS first_rank
            FROM ranked
        )
        SELECT * FROM bounds LEFT JOIN ranked
          ON rank>=first_rank AND rank<first_rank+:size ORDER BY rank"""),
        {"idx": index + 1, "account": account, "start": start, "size": size},
    ).all()
    if rows[0].first_rank is None:
        return Response(status=404)
    entries = [
        {
            "rank": r.rank,
            "accountid": r.accountid,
            "account_name": r.account_name,
            "stat_value": r.stat_value,
        }
        for r in rows
        if r.rank is not None
    ]
    return _json(
        {"app_id": app, "stat_index": index, "total": rows[0].total, "entries": entries}
    )


def _http(db: Session, request: Request) -> Response:
    token = os.getenv("UNISPY_MUIS_HTTP_TOKEN", "").strip()
    if not token:
        return Response(status=503)
    auth = request.headers.get("authorization", "")
    if not hmac.compare_digest(auth.encode(), b"Bearer " + token.encode()):
        return Response(status=401, headers={"www-authenticate": "Bearer"})
    path = request.path
    query = dict(parse_qsl(request.query, max_num_fields=24))
    if match := re.fullmatch(r"/accounts/([0-9]+)/stats", path):
        return _stats(db, request, _uint(match[1]), query)
    if request.method not in ("GET", "HEAD"):
        return Response(status=405)
    if match := re.fullmatch(r"/accounts/([0-9]+)", path):
        return _one(
            db.execute(
                text(
                    "SELECT accountid,username FROM sce.mas_accounts WHERE accountid=:id"
                ),
                {"id": _uint(match[1])},
            ).one_or_none()
        )
    if match := re.fullmatch(r"/accounts/by-name/([^/]+)", path):
        name = unquote(match[1])
        if "\0" in name:
            return Response(status=400)
        return _one(
            db.execute(
                text(
                    "SELECT accountid,username FROM sce.mas_accounts WHERE username=:name"
                ),
                {"name": name},
            ).one_or_none()
        )
    if match := re.fullmatch(r"/leaderboards/players(?:/around/([0-9]+))?", path):
        return _ranking(db, query, match[1])
    if match := re.fullmatch(r"/clans/([0-9]+)(/members)?", path):
        clan = _uint(match[1])
        if match[2]:
            rows = db.execute(
                text("""SELECT accountid,username AS account_name,joined_at
                FROM sce.muis_clan_members JOIN sce.mas_accounts USING(accountid)
                WHERE clan_id=:clan ORDER BY joined_at,accountid"""),
                {"clan": clan},
            )
            return _json([row._asdict() for row in rows])
        return _one(
            db.execute(
                text("""SELECT clanid AS clan_id,app_id,name,leader_accountid,created_at,
                      (SELECT count(*) FROM sce.muis_clan_members WHERE clan_id=clanid) AS member_count
                      FROM sce.muis_clans WHERE clanid=:clan"""),
                {"clan": clan},
            ).one_or_none()
        )
    if path == "/announcements":
        return _json(
            [row._asdict() for row in announcements(db, _uint(query["app_id"]))]
        )
    if path == "/universe/status":
        return _json(world_status(db, _uint(query["app_id"])))
    return Response(status=404)


def handle(db: Session, request: Request) -> Response:
    if request.method in ("OPEN", "TCP", "CLOSE"):
        return process(db, request, "muis", handle_app)
    if request.method not in ("GET", "HEAD", "POST"):
        return Response(status=405)
    try:
        return _http(db, request)
    except (KeyError, ValueError, RecursionError):
        return Response(status=400)
