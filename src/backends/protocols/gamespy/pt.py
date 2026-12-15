"""GameSpy patch lookup, usage accounting, subscription checks and FilePlanet."""

import re
import time
from urllib.parse import parse_qsl

from sqlalchemy import text
from sqlalchemy.orm import Session

from core.contracts.gateway import Request, Response

_TEXT = {"content-type": "text/plain; charset=utf-8"}
_VERSION = "/motd/vercheck.asp"
_BEACON = "/motd/motd.asp"


def _number(raw: str, bits: int = 32, signed: bool = True) -> int:
    if not re.fullmatch(r"[+-]?[0-9]+", raw):
        raise ValueError("Invalid number")
    value = int(raw)
    limit = 2 ** (bits - 1 if signed else bits)
    if not (-limit if signed else 0) <= value < limit:
        raise ValueError("Out of range")
    return value


def _cookie(value: int) -> int | None:
    """Integer arithmetic used by the original subscription client."""
    if not 0 <= value <= (2**63 - 1) // 10:
        return None
    result = value * 10 - 239 - (value // 4) * 16
    for x in range(value // 43 - 1, value // 43 + 999):
        delta = value - (x * 128 + 183) // 3
        if delta < 0:
            break
        if delta <= 21:
            result += 256
            break
    return result


def _subscription(db: Session, params: dict[str, str]) -> bytes:
    uid = _number(params["userid"], signed=False) if "userid" in params else None
    cookie = _cookie(_number(params["cookie"], 64)) if "cookie" in params else None
    if (
        uid is None
        or not params.get("email")
        or not db.scalar(
            text("""
        SELECT 1 FROM gamespy.pt_subscriptions s JOIN gamespy.users u ON u.id=s.user_id
        WHERE u.id=:uid AND lower(u.email)=lower(:email) AND NOT u.deleted AND NOT u.banned
          AND s.tier>0 AND (s.expires_at IS NULL OR s.expires_at>now())
    """),
            {"uid": uid, "email": params["email"]},
        )
    ):
        return b"\\isreg\\0"
    return b"\\isreg\\1" + (
        f"\\cookie\\{cookie}\\".encode() if cookie is not None else b""
    )


def file_download(
    db: Session, params: dict[str, str], *, arcade: bool = False
) -> Response:
    """Arcade shares the files but has a larger line buffer than the old PT SDK."""
    headers = (
        {
            "content-type": "text/plain; charset=Windows-1252",
            "cache-control": "no-cache",
        }
        if arcade
        else _TEXT
    )
    invalid = Response(status=503 if arcade else 500, headers=headers)
    # Read metadata and mirrors from one snapshot even if the catalog is republished.
    rows = db.execute(
        text("""
        WITH selected AS (
          SELECT * FROM gamespy.pt_files WHERE file_id=:id AND gamename IN ('',:game)
          ORDER BY (gamename=:game) DESC LIMIT 1
        )
        SELECT description,size,name,url FROM selected LEFT JOIN gamespy.pt_file_mirrors
          USING (file_id,gamename) ORDER BY display_order LIMIT :limit
    """),
        {
            "id": _number(params["file"]),
            "limit": 4097 if arcade else 33,
            "game": params.get("gamename", "").strip().lower(),
        },
    ).all()
    if not rows:
        return Response(status=404, headers=headers)
    lines = [rows[0].description, rows[0].size]
    if (
        not arcade
        and (
            any(not v.strip() for v in lines)
            or len(lines[1].encode()) > 63
            or len(rows) > 32
        )
        or len(rows) > 4096
    ):
        return invalid
    for row in rows:
        if row.name is not None:
            if any(
                (not arcade and not v.strip()) or "\t" in v for v in (row.name, row.url)
            ):
                return invalid
            lines.append(f"{row.name}\t{row.url}")
    if any(
        (not arcade and len(line.encode()) > 253) or "\r" in line or "\n" in line
        for line in lines
    ):
        return invalid
    return Response(body=("\r\n".join(lines) + "\r\n").encode(), headers=headers)


def _observe(db: Session, p: dict[str, object]) -> None:
    db.execute(
        text("""
        INSERT INTO gamespy.pt_products AS t (product_id,gamename,first_seen,last_seen)
        VALUES (:product,coalesce(:game,''),:ts,:ts) ON CONFLICT (product_id)
        DO UPDATE SET last_seen=greatest(t.last_seen,excluded.last_seen),
        gamename=coalesce(nullif(t.gamename,''),excluded.gamename)
    """),
        p,
    )
    db.execute(
        text("""
        INSERT INTO gamespy.pt_distributions AS t (product_id,distribution_id,first_seen,last_seen)
        VALUES (:product,:dist,:ts,:ts) ON CONFLICT (product_id,distribution_id)
        DO UPDATE SET last_seen=greatest(t.last_seen,excluded.last_seen)
    """),
        p,
    )
    db.execute(
        text("""
        INSERT INTO gamespy.pt_versions AS t (product_id,version_unique_id,display_name,first_seen,last_seen)
        VALUES (:product,:version,:version,:ts,:ts) ON CONFLICT (product_id,version_unique_id)
        DO UPDATE SET last_seen=greatest(t.last_seen,excluded.last_seen)
    """),
        p,
    )


def _usage(db: Session, p: dict[str, object]) -> None:
    # _observe holds the product row lock to the end of this transaction.
    kind = "use"
    if p["unique"] or p["uid"] is not None:
        identity = f"unique:{p['unique']}" if p["unique"] else f"gp:{p['uid']}"
        p = {**p, "identity": identity}
        previous = db.scalar(
            text("""
            SELECT current_version FROM gamespy.pt_usage_state
            WHERE product_id=:product AND user_identity=:identity FOR UPDATE
        """),
            p,
        )
        if previous is None:
            kind = "install"
        elif previous != p["version"]:
            kind = "upgrade"
        db.execute(
            text("""
            INSERT INTO gamespy.pt_usage_state AS t
            (product_id,user_identity,current_version,current_distribution_id,first_seen,last_seen)
            VALUES (:product,:identity,:version,:dist,:ts,:ts)
            ON CONFLICT (product_id,user_identity) DO UPDATE SET
              current_version=excluded.current_version,current_distribution_id=excluded.current_distribution_id,
              last_seen=greatest(t.last_seen,excluded.last_seen)
        """),
            p,
        )
    db.execute(
        text("""
        INSERT INTO gamespy.pt_usage_events
        (user_id,product_id,version_unique_id,distribution_id,unique_id,gamename,created_at,event_kind)
        VALUES (:uid,:product,:version,:dist,:unique,:game,:ts,:kind)
    """),
        {**p, "kind": kind},
    )
    db.execute(
        text("""
        INSERT INTO gamespy.pt_usage_hourly AS t
        (bucket_start,product_id,version_unique_id,distribution_id,installs,upgrades,uses)
        VALUES (:bucket,:product,:version,:dist,:installs,:upgrades,1)
        ON CONFLICT (bucket_start,product_id,version_unique_id,distribution_id)
        DO UPDATE SET installs=t.installs+excluded.installs,upgrades=t.upgrades+excluded.upgrades,uses=t.uses+1
    """),
        {**p, "installs": int(kind == "install"), "upgrades": int(kind == "upgrade")},
    )


def _patch(db: Session, p: dict[str, object]) -> Response:
    route = db.execute(
        text("""
        WITH target AS (
            SELECT product_id,version_unique_id FROM gamespy.pt_current_versions
            WHERE product_id=:product AND (any_distribution OR distribution_id=:dist)
            ORDER BY any_distribution LIMIT 1
        )
        SELECT r.mandatory,r.file_id,r.download_url,coalesce(nullif(v.display_name,''),r.end_version) AS title
        FROM target t JOIN gamespy.pt_products p USING(product_id)
        JOIN gamespy.pt_versions s ON s.product_id=t.product_id AND s.version_unique_id=:version
        LEFT JOIN gamespy.pt_versions v ON v.product_id=t.product_id AND v.version_unique_id=t.version_unique_id
        JOIN gamespy.pt_patch_routes r ON r.product_id=t.product_id AND r.end_version=t.version_unique_id
        WHERE p.enabled AND NOT s.internal AND r.enabled AND r.end_version<>:version
          AND (r.any_start_version OR r.start_version=:version) AND (r.any_distribution OR r.distribution_id=:dist)
        ORDER BY r.any_start_version,r.any_distribution,r.route_id LIMIT 1
    """),
        p,
    ).first()
    if route is None:
        return Response(body=b"\\newver\\0\\final\\", headers=_TEXT)
    url = route.download_url or ""
    if (
        len(route.title.encode()) > 254
        or len(url.encode()) > 100
        or re.search(r"[\\\r\n]", route.title + url)
    ):
        return Response(status=500, headers=_TEXT)
    body = (
        f"\\newver\\1\\lockout\\{int(route.mandatory)}\\fpfileid\\{route.file_id or 0}"
        f"\\newvername\\{route.title}\\dlurl\\{url}\\final\\"
    )
    return Response(body=body.encode(), headers=_TEXT)


def handle(db: Session, request: Request) -> Response:
    path = request.path
    if path not in {_VERSION, _BEACON, "/dlfileraw.asp", "/motd/validate.asp"}:
        return Response(status=404)
    if request.method not in {"GET", "HEAD"}:
        return Response(status=405, headers={"allow": "GET, HEAD"})
    if request.method == "HEAD" and path in {_VERSION, _BEACON}:
        return Response(headers=_TEXT)
    try:
        params: dict[str, str] = {}
        for name, value in parse_qsl(
            request.query, keep_blank_values=True, max_num_fields=64, errors="strict"
        ):
            if name in params or "\0" in value or len(value.encode()) > 1024:
                raise ValueError("Invalid PT query")
            params[name] = value
        if path == "/dlfileraw.asp":
            return file_download(db, params)
        if path == "/motd/validate.asp":
            return Response(body=_subscription(db, params), headers=_TEXT)
        now = int(time.time())
        p: dict[str, object] = {
            "product": _number(params["productid"]),
            "version": params["versionuniqueid"],
            "dist": _number(params.get("distid", "0")),
            "uid": _number(params["userid"]) if "userid" in params else None,
            "unique": params.get("uniqueid", "").strip() or None,
            "game": params.get("gamename", "").strip().lower() or None,
            "ts": now,
            "bucket": now - now % 3600,
        }
    except (ValueError, KeyError):
        return Response(status=400, headers=_TEXT)
    _observe(db, p)
    if path == _BEACON or "userid" in params or params.get("uniqueid"):
        _usage(db, p)
    return _patch(db, p) if path == _VERSION else Response(headers=_TEXT)
