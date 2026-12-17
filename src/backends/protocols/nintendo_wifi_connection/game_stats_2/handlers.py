"""GameStats2 HTTP dispatch, one-use challenges and operator export."""

from core.settings import runtime_options
import base64
import re
import secrets
import string
import struct
import time
from datetime import UTC, datetime
from ipaddress import ip_address

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import core.contracts.nintendo_wifi_connection.game_stats_2_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.nintendo_wifi_connection.rankings import (
    MAX_CATEGORY,
    UINT32_MAX,
    TitleKey,
    Upload,
)
from core.contracts.nintendo_wifi_connection.rankings import (
    GameStats2Result,
)

from . import data
from .protocol import rankings
from .requests import GameStats2Request
from .responses import GameStats2Response

_PREFIX = "UNISPY_DWC_GAMESTATS2_"
_TITLE = re.compile(r"[a-zA-Z0-9_-]+")
_ROUTE = re.compile(r"/([a-zA-Z0-9_-]+)/web/(client/(?:get|put)2?|admin/getcsv)\.asp")


def _reply(
    body: bytes, status: int = 200, media: str = "text/html"
) -> GameStats2Result:
    return GameStats2Result(
        status=status,
        body=body,
        headers={
            "Content-Type": media,
            "Server": "GSTPRDSTATSWEB2",
            "X-Powered-By": "ASP.NET",
        },
    )


def _signed(key: TitleKey, body: bytes) -> GameStats2Result:
    # The reusable title salt stays with the challenge authority.
    result = _reply(body)
    result.proof = key.response_proof(body)
    return result


def _key(db: Session, title: str) -> TitleKey | None:
    overrides: dict[str, TitleKey] = {}
    for item in runtime_options.get(_PREFIX + "TITLES", "").split(","):
        if not item.strip():
            continue
        name, _, raw_key = item.partition(":")
        name = name.strip().lower()
        if not _TITLE.fullmatch(name) or name in overrides:
            raise ValueError("Invalid or duplicate GameStats2 title")
        overrides[name] = TitleKey.parse(raw_key.strip())
    return overrides.get(title) or data.lookup(db, title)


def _uint(value: str, name: str, minimum: int = 0, maximum: int = UINT32_MAX) -> int:
    if not re.fullmatch(r"[0-9]{1,10}", value) or not minimum <= int(value) <= maximum:
        raise ValueError(f"invalid {name}")
    return int(value)


def _admin_allowed(client_ip: str) -> bool:
    if (
        runtime_options.get(_PREFIX + "ENVIRONMENT", "production").strip().lower()
        == "development"
    ):
        return True
    try:
        allowed = {
            ip_address(item.strip())
            for item in runtime_options.get(_PREFIX + "ADMIN_ALLOWED_IPS", "").split(
                ","
            )
            if item.strip()
        }
    except ValueError:
        return False
    return ip_address(client_ip) in allowed


def _csv(db: Session, title: str, query: dict[str, str]) -> GameStats2Result:
    try:
        sort = query.get("sort", "0")
        if sort not in {"0", "1"}:
            raise ValueError("invalid sort")
        region = _uint(query.get("region", "255"), "region", 1)
        pid = _uint(query["pid"], "pid") if "pid" in query else None
        category = (
            _uint(query["category"], "category", 0, MAX_CATEGORY)
            if "category" in query
            else None
        )
        limit = _uint(query.get("limit", "100"), "limit", 1, 5000)
    except ValueError as exc:
        return _reply(str(exc).encode(), 400)
    since = 0
    if "since" in query:
        try:
            since = int(
                datetime.strptime(query["since"], "%Y-%m-%d-%H-%M-%S")
                .replace(tzinfo=UTC)
                .timestamp()
            )
        except ValueError:
            return _reply(b"invalid since", 400)
    body = bytearray()
    for group, row in data.export(
        db, title, sort == "1", region, pid, category, limit, since
    ):
        instant = datetime.fromtimestamp(row.updated_at, UTC)
        # The legacy exporter places the region and UTC timestamp in one column.
        stamp = f"{instant:%a %b} {instant.day:2d} {instant:%H:%M:%S UTC %Y}"
        body.extend(f"{row.pid}\t{group}\t{row.region} {stamp}\t{row.score}\t".encode())
        body.extend(base64.urlsafe_b64encode(row.data) + b"\r\n")
    return _reply(bytes(body), media="text/plain; charset=utf-8")


def _client(
    db: Session,
    title: str,
    key: TitleKey,
    endpoint: str,
    request: fnt.GameStats2Request,
) -> GameStats2Result:
    query = request.fields
    try:
        pid = _uint(query.get("pid", ""), "Gamestats2 profile ID")
    except ValueError:
        return _reply(b"invalid Gamestats2 profile ID", 400)
    now = int(time.time())
    if "hash" not in query:
        try:
            ttl = _uint(
                runtime_options.get(_PREFIX + "CHALLENGE_TTL_SECS", "120"),
                "challenge TTL",
                1,
            )
        except ValueError:
            return _reply(b"Gamestats2 configuration unavailable", 500)
        token = "".join(
            secrets.choice(string.ascii_letters + string.digits) for _ in range(32)
        ).encode()
        if not data.issue(
            db, title, endpoint, pid, key.challenge_hash(token), now, ttl
        ):
            return _reply(b"Gamestats2 storage unavailable", 500)
        return _reply(token)
    if not request.has_data:
        return _reply(b"missing Gamestats2 data", 400)
    if not data.consume(db, title, endpoint, pid, query["hash"], now):
        return _reply(b"invalid Gamestats2 challenge", 403)
    command = request.upload if endpoint.startswith("put") else request.ranking
    if command is None:
        return _reply(b"invalid Gamestats2 data", 400)
    if data.banned(db, title, pid, command.region):
        return _reply(b"Gamestats2 profile is banned", 403)
    if isinstance(command, Upload):
        data.upload(db, title, pid, command, now)
        return _signed(key, b"done")
    total, rows = data.read(db, title, pid, command, now)
    return _signed(key, rankings(command.mode, rows, total, now))


class GameStats2Handler(HandlerBase[GameStats2Request]):
    _request: GameStats2Request
    _result: GameStats2Result
    response: GameStats2Response

    def _request_check(self) -> None:
        self._error = self._request.check()

    def _data_operate(self) -> None:
        if self._error:
            self._result = GameStats2Result(status=self._error)
            return
        self._result = self._process(self._session, self._request.data)

    def _process(self, db: Session, request: fnt.GameStats2Request) -> GameStats2Result:
        route = _ROUTE.fullmatch(request.path)
        if not route:
            return _reply(b"unknown Gamestats2 route", 404)
        if request.method != "GET":
            return _reply(b"method not allowed", 405)
        title = route[1].lower()
        query = request.fields
        try:
            with db.begin_nested():
                try:
                    key = _key(db, title)
                except ValueError:
                    return _reply(b"Gamestats2 configuration unavailable", 500)
                if key is None:
                    return _reply(b"unknown Gamestats2 title", 404)
                if request.prepare:
                    if not route[2].startswith("client/"):
                        return GameStats2Result(status=400)
                    # Only the stream parameters, never the challenge/signature salt.
                    return GameStats2Result(
                        body=struct.pack(">4I", *key[1:]),
                        headers={"Cache-Control": "no-store"},
                    )
                if route[2] == "admin/getcsv":
                    if not _admin_allowed(request.client_ip):
                        return _reply(b"forbidden", 403)
                    return _csv(db, title, query)
                return _client(db, title, key, request.path.rsplit("/", 1)[1], request)
        except SQLAlchemyError:
            return _reply(b"Gamestats2 storage unavailable", 500)
