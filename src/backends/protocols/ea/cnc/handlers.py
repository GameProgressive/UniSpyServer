"""C&C Online public title files, count snapshots and unverified ladder reports."""

import os
import re
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qs

from sqlalchemy.orm import Session

from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.gateway import Request, Response

from . import data as storage
from .requests import CNCOnlineRequest
from .responses import CNCOnlineResponse

_GAMES = {"ccgenerals", "ccgenzh"}
_ASSET = re.compile(
    r"/(?:servserv/(?:generals|GeneralsZH)/[a-zA-Z0-9_.-]*\.txt"
    r"|u/f/eagames/redalert3/patches/livesite/config\.txt"
    r"|(?:ccgenerals|ccgenzh)/display\.html)"
)
_NUMERIC = (b"seed", b"slotNum", b"winningTeam", b"duration", b"ladderPort")
_FLAGS = (b"sawDesync", b"sawGameEnd", b"disconEnd", b"isQM")
_STATS = (
    b"playerID",
    b"locale",
    b"unitsKilled",
    b"unitsLost",
    b"unitsBuilt",
    b"buildingsKilled",
    b"buildingsLost",
    b"buildingsBuilt",
    b"fps",
    b"cash",
    b"capturedTech",
    b"discon",
)


def _integer(value: bytes) -> int:
    if not re.fullmatch(rb"[+-]?[0-9]+", value):
        raise ValueError("Missing decimal value")
    number = int(value)
    if not -(1 << 63) <= number < 1 << 63:
        raise ValueError("Integer out of bounds")
    return number


def valid_report(body: bytes) -> bool:
    """Keep names in the client's code page. Only the keys and numbers are ASCII."""
    if (
        not 16 <= len(body) <= 16384
        or body[-16:] != b",size=%010d" % len(body)
        or re.search(rb"[\x00-\x1f\x7f]", body)
    ):
        return False
    fields = {}
    for field in body.split(b","):
        key, eq, value = field.partition(b"=")
        if (
            not eq
            or len(value) > 1024
            or not 1 <= len(key) <= 32
            or not key.isalnum()
            or key in fields
        ):
            return False
        fields[key] = value
    try:
        for key in _NUMERIC:
            _integer(fields[key])
        if any(fields[key] not in (b"0", b"1") for key in _FLAGS):
            return False
        count = _integer(fields[b"numPlayers"])
        if not 1 <= count <= 8 or not fields[b"map"] or not fields[b"ladderIP"]:
            return False
        for index in range(count):
            suffix = str(index).encode()
            if b"player" + suffix not in fields or b"side" + suffix not in fields:
                return False
            for stat in _STATS:
                _integer(fields[stat + suffix])
            # The released Zero Hour client omits teamN.
            if b"team" + suffix in fields:
                _integer(fields[b"team" + suffix])
    except (KeyError, ValueError):
        return False
    return True


def _report(db: Session, request: Request) -> Response:
    game = os.getenv("UNISPY_CNC_ONLINE_LADDER_GAME", "")
    if game not in _GAMES:
        return Response(status=503, close=True)
    if not valid_report(request.body):
        return Response(status=400, close=True)
    storage.insert_cnc_ladder_reports(
        db, {"game": game, "ip": request.client_ip, "body": request.body}
    )
    return Response(close=True)


def _valid_asset(path: str, body: bytes, modified: str) -> bool:
    if not modified.isascii() or not modified.isprintable():
        return False
    try:
        parsedate_to_datetime(modified)
    except (TypeError, ValueError, OverflowError):
        return False
    if path.endswith("/config.txt"):
        return len(body) >= 100 and body.endswith(b"\n")
    if path.endswith("/count.txt"):
        try:
            count = body.decode().strip().rsplit("\\", 1)[-1]
        except UnicodeDecodeError:
            return False
        return bool(re.fullmatch(r"\+?[0-9]{1,10}", count) and int(count) < 1 << 32)
    return True


class CNCOnlineHandler(HandlerBase[CNCOnlineRequest]):
    _request: CNCOnlineRequest
    _result: Response
    response: CNCOnlineResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request)

    def _process(self, db: Session, request: CNCOnlineRequest) -> Response:
        if request.method in ("OPEN", "CLOSE"):
            return Response()
        if request.method == "TCP":
            return _report(db, request)
        if request.method not in ("GET", "HEAD"):
            return Response(status=405)
        path = request.path
        if path == "/software/launch/arcadecount2.dll":
            try:
                names = parse_qs(
                    request.query, keep_blank_values=True, max_num_fields=64
                ).get("svcname", [])
            except ValueError:
                return Response(status=400)
            if len(names) != 1:
                return Response(status=400)
            if names[0] not in _GAMES:
                return Response(status=404)
            path = f"/{names[0]}/count.txt"
        elif not _ASSET.fullmatch(path):
            return Response(status=404)
        row = storage.select_cnc_content(db, {"path": path[1:]}).first()
        if row is None:
            return Response(status=404)
        body = bytes(row.body)
        if not _valid_asset(path, body, row.last_modified):
            return Response(status=503)
        return Response(
            headers={
                "Content-Type": "text/html" if path.endswith(".html") else "text/plain",
                "Content-Length": str(len(body)),
                "Last-Modified": row.last_modified,
                "Cache-Control": "no-cache",
            },
            body=body if request.method == "GET" else b"",
        )
