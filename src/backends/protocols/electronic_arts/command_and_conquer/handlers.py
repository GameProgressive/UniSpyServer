"""C&C Online public title files, count snapshots and unverified ladder reports."""

from core.settings import runtime_options
import re
from email.utils import parsedate_to_datetime

from sqlalchemy.orm import Session

import core.contracts.electronic_arts.command_and_conquer_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.electronic_arts.command_and_conquer_results import CNCOnlineResult

from . import data as storage
from .requests import CNCOnlineRequest
from .responses import CNCOnlineResponse

_GAMES = {"ccgenerals", "ccgenzh"}
_ASSET = re.compile(
    r"/(?:servserv/(?:generals|GeneralsZH)/[a-zA-Z0-9_.-]*\.txt"
    r"|u/f/eagames/redalert3/patches/livesite/config\.txt"
    r"|(?:ccgenerals|ccgenzh)/display\.html)"
)


def _report(db: Session, request: fnt.CNCOnlineRequest) -> CNCOnlineResult:
    game = runtime_options.get("UNISPY_CNC_ONLINE_LADDER_GAME", "")
    if game not in _GAMES:
        return CNCOnlineResult(status=503, close=True)
    if request.command.report is None:
        return CNCOnlineResult(status=400, close=True)
    storage.insert_cnc_ladder_reports(
        db, {"game": game, "ip": request.client_ip, "body": request.command.report}
    )
    return CNCOnlineResult(close=True)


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
    _result: CNCOnlineResult
    response: CNCOnlineResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.CNCOnlineRequest) -> CNCOnlineResult:
        if request.method in ("OPEN", "CLOSE"):
            return CNCOnlineResult()
        if request.method == "TCP":
            return _report(db, request)
        if request.method not in ("GET", "HEAD"):
            return CNCOnlineResult(status=405)
        path = request.path
        if path == "/software/launch/arcadecount2.dll":
            names = request.command.names
            if len(names) != 1:
                return CNCOnlineResult(status=400)
            if names[0] not in _GAMES:
                return CNCOnlineResult(status=404)
            path = f"/{names[0]}/count.txt"
        elif not _ASSET.fullmatch(path):
            return CNCOnlineResult(status=404)
        row = storage.select_cnc_content(db, {"path": path[1:]}).first()
        if row is None:
            return CNCOnlineResult(status=404)
        body = bytes(row.body)
        if not _valid_asset(path, body, row.last_modified):
            return CNCOnlineResult(status=503)
        return CNCOnlineResult(
            headers={
                "Content-Type": "text/html" if path.endswith(".html") else "text/plain",
                "Content-Length": str(len(body)),
                "Last-Modified": row.last_modified,
                "Cache-Control": "no-cache",
            },
            body=body if request.method == "GET" else b"",
        )
