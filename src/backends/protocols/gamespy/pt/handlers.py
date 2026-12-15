"""GameSpy patch lookup, usage accounting, subscription checks and FilePlanet."""

import re
import time
from urllib.parse import parse_qsl

from sqlalchemy.orm import Session

from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.gateway import Response

from . import data as storage
from .requests import PTRequest
from .responses import PTResponse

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
        or not storage.select_pt_subscriptions(
            db, {"uid": uid, "email": params["email"]}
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
    rows = storage.with_pt_files(
        db,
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
    storage.insert_pt_products(db, p)
    storage.insert_pt_distributions(db, p)
    storage.insert_pt_versions(db, p)


def _usage(db: Session, p: dict[str, object]) -> None:
    # _observe holds the product row lock to the end of this transaction.
    kind = "use"
    if p["unique"] or p["uid"] is not None:
        identity = f"unique:{p['unique']}" if p["unique"] else f"gp:{p['uid']}"
        p = {**p, "identity": identity}
        previous = storage.select_pt_usage_state(db, p)
        if previous is None:
            kind = "install"
        elif previous != p["version"]:
            kind = "upgrade"
        storage.insert_pt_usage_state(db, p)
    storage.insert_pt_usage_events(db, {**p, "kind": kind})
    storage.insert_pt_usage_hourly(
        db,
        {**p, "installs": int(kind == "install"), "upgrades": int(kind == "upgrade")},
    )


def _patch(db: Session, p: dict[str, object]) -> Response:
    route = storage.with_pt_current_versions(db, p).first()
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


class PTHandler(HandlerBase[PTRequest]):
    _request: PTRequest
    _result: Response
    response: PTResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request)

    def _process(self, db: Session, request: PTRequest) -> Response:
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
                request.query,
                keep_blank_values=True,
                max_num_fields=64,
                errors="strict",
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
