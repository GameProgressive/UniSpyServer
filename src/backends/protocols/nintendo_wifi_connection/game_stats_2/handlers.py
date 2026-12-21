"""GameStats2 HTTP dispatch, one-use challenges and operator export."""

import re
import time
from ipaddress import ip_address

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

import core.contracts.nintendo_wifi_connection.game_stats_2_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.nintendo_wifi_connection.rankings import (
    UINT32_MAX,
    GameStats2Result,
    Upload,
)
from core.settings import runtime_options

from . import data
from .requests import GameStats2Request
from .responses import GameStats2Response

_PREFIX = "UNISPY_DWC_GAMESTATS2_"


def _reply(outcome: str = "", status: int = 200) -> GameStats2Result:
    return GameStats2Result(status=status, outcome=outcome)


def _enabled(db: Session, title: str) -> bool:
    # Configured overrides can enable titles absent from the database.
    names = {
        entry.partition(":")[0].strip().lower()
        for entry in runtime_options.get(_PREFIX + "TITLES", "").split(",")
    }
    return title in names or data.enabled(db, title)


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


def _client(
    db: Session,
    title: str,
    endpoint: str,
    request: fnt.GameStats2Request,
) -> GameStats2Result:
    pid = request.profile
    if pid is None:
        return _reply("invalid_profile", 400)
    now = int(time.time())
    if not request.redeem_lease:
        try:
            ttl = _uint(
                runtime_options.get(_PREFIX + "CHALLENGE_TTL_SECS", "120"),
                "challenge TTL",
                1,
            )
        except ValueError:
            return _reply("configuration_unavailable", 500)
        if len(request.lease_id) != 32:
            return _reply("invalid_challenge", 400)
        if not data.issue(db, title, endpoint, pid, request.lease_id, now, ttl):
            return _reply("storage_unavailable", 500)
        return _reply("")
    if not request.has_data:
        return _reply("missing_data", 400)
    if not data.consume(db, title, endpoint, pid, request.lease_id, now):
        return _reply("invalid_challenge", 403)
    command = request.upload if endpoint in {"put", "put2"} else request.ranking
    if command is None:
        return _reply("invalid_data", 400)
    if data.banned(db, title, pid, command.region):
        return _reply("profile_is_banned", 403)
    if isinstance(command, Upload):
        data.upload(db, title, pid, command, now)
        return _reply("done")
    total, rows = data.read(db, title, pid, command, now)
    return _reply("").model_copy(update={"page": (command.mode, rows, total, now)})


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
        title = request.title
        if request.action not in ("get", "get2", "put", "put2", "export"):
            return GameStats2Result(status=404)
        try:
            with db.begin_nested():
                if not _enabled(db, title):
                    return _reply("unknown_title", 404)
                if request.action == "export":
                    if not _admin_allowed(request.client_ip):
                        return _reply("forbidden", 403)
                    if not request.export_options:
                        return GameStats2Result(status=400)
                    return GameStats2Result(
                        export_rows=list(
                            data.export(db, title, *request.export_options)
                        )
                    )
                return _client(db, title, request.action, request)
        except SQLAlchemyError:
            return _reply("storage_unavailable", 500)
