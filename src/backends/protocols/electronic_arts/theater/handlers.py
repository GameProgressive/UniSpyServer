"""EA Theater discovery, game state and host notification."""

from core.settings import runtime_options
import secrets
import time
from base64 import b64encode

from sqlalchemy.orm import Session

import core.contracts.electronic_arts.theater_requests as fnt
from backends.library.abstractions.contracts import DataResponse
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.electronic_arts import theater_commands as api
from core.contracts.electronic_arts.commands import Reply, message
from core.contracts.electronic_arts.frames import Frame
from core.contracts.gateway import Request

from . import requests as req
from . import responses as res
from .data import Game, Store

_KEYS = {
    name.lower(): name
    for name in (
        "GID",
        "LID",
        "UGID",
        "IP",
        "PORT",
        "EKEY",
        "SECRET",
        "JOIN",
        "MAX-PLAYERS",
        "AP",
        "QUEUE-LENGTH",
        "PID",
        "UID",
        "R-UID",
        "R-U-accid",
        "CID",
        "NAME",
        "TICKET",
        "PTYPE",
        "PL",
        "R-USER",
        "R-INT-IP",
        "R-INT-PORT",
        "INT-IP",
        "INT-PORT",
    )
}


def _fields(frame: Frame) -> dict[str, str]:
    # Preserve spelling of game-specific extension keys.
    return {
        _KEYS.get(key.lower(), key): val[1:-1]
        if len(val) >= 2 and val.startswith('"') and val.endswith('"')
        else val
        for key, val in frame.fields.items()
        if key.lower() != "tid"
    }


def _create(store: Store, request: Request, frame: Frame) -> Reply:
    data = _fields(frame)
    data.pop("GID", None)
    data["IP"] = request.client_ip
    data["EKEY"] = b64encode(secrets.token_bytes(16)).decode()
    data["SECRET"] = (
        data.get("SECRET", "").strip() or b64encode(secrets.token_bytes(64)).decode()
    )
    data.setdefault("LID", "1")
    data.setdefault("AP", "0")
    data.setdefault("QUEUE-LENGTH", "0")
    game = store.create(data)
    join = data.get("JOIN", "O")
    return Reply(
        frames=[
            message(
                "CGAM",
                frame.identifier,
                {
                    "TID": frame.tid,
                    "LID": "1",
                    "GID": game.gid,
                    "UGID": data.get("UGID", ""),
                    "MAX-PLAYERS": data.get("MAX-PLAYERS", "0"),
                    "EKEY": data["EKEY"],
                    "SECRET": data["SECRET"],
                    "JOIN": join,
                    "J": join,
                },
            )
        ]
    )


def _enter(game: Game, frame: Frame, pid: str, player: dict[str, str]) -> Reply:
    lobby = player.get("LID", "1")
    info = game.fields
    pl = info.get("PL", "PC")
    ip = info["IP"]
    port = info.get("PORT", "0")
    first = message(
        "EGAM", frame.identifier, {"TID": frame.tid, "LID": lobby, "GID": game.gid}
    )
    second = message(
        "EGEG",
        frame.identifier,
        {
            "TID": frame.tid,
            "PL": pl,
            "TICKET": 0,
            "PID": pid,
            "I": ip,
            "P": port,
            "HUID": 1,
            "EKEY": info["EKEY"],
            "INT-IP": info.get("INT-IP", ip),
            "INT-PORT": info.get("INT-PORT", port),
            "SECRET": info["SECRET"],
            "UGID": info.get("UGID", ""),
            "LID": lobby,
            "GID": game.gid,
        },
    )
    player.update(TID=frame.tid, LID=lobby, PL=pl)
    player.setdefault("TICKET", "0")
    player.setdefault("PTYPE", "P")
    for key in ("NAME", "UID", "R-USER", "R-UID", "R-U-accid"):
        player.setdefault(key, pid)
    for key in ("IP", "PORT"):
        player["INT-" + key] = player.setdefault("R-INT-" + key, player[key])
    notify = message("EGRQ", frame.identifier, player)
    return Reply(
        frames=[first, second],
        notifications={game.owner: notify},
    )


def _store(db: Session, request: fnt.RequestBase) -> Store:
    timeout = int(runtime_options.get("UNISPY_THEATER_ACTIVITY_TIMEOUT_SECS", "3600"))
    if not 1 <= timeout <= 86400:
        raise ValueError("Invalid Theater timeout")
    return Store(db, request.connection_id, timeout)


def _reply(frame: Frame, **fields) -> Reply:
    return Reply(
        frames=[message(frame.kind, frame.identifier, {"TID": frame.tid, **fields})]
    )


def _player(store: Store, request: fnt.RequestBase, frame: Frame) -> Reply:
    if frame.kind in {"EGAM", "PENT", "UPLA"}:
        store.admission()
    data = _fields(frame)
    game = store.game(data.pop("GID", ""))
    pid = next(
        (
            data[k]
            for k in ("PID", "UID", "R-UID", "R-U-accid", "CID", "NAME")
            if data.get(k, "").strip()
        ),
        "",
    )
    data.update(
        GID=str(game.gid), PID=pid, IP=request.client_ip, PORT=str(request.client_port)
    )
    store.player(game, pid, frame.kind, data)
    if frame.kind == "EGAM":
        return _enter(game, frame, pid, data)
    if frame.kind == "UPLA":
        return Reply()
    return _reply(frame, PID=pid)


class ServiceHandler(HandlerBase[req.RequestBase]):
    _request: req.RequestBase
    _result: Reply
    response: DataResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        try:
            with self._session.begin_nested():
                result = self.run(self._session, self._request.data)
        except ValueError:
            result = Reply(close=self._request.data.method != "UDP")
        self._result = (
            type(self)
            .__annotations__["_result"]
            .model_validate(result, from_attributes=True)
        )

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        raise NotImplementedError


class ConnectHandler(ServiceHandler):
    _request: req.ConnectRequest
    _result: api.ConnectResult
    response: res.ConnectResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return Reply()


class DisconnectHandler(ServiceHandler):
    _request: req.DisconnectRequest
    _result: api.DisconnectResult
    response: res.DisconnectResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        _store(db, request).close()
        return Reply()


class KeepAliveHandler(ServiceHandler):
    _request: req.KeepAliveRequest
    _result: api.KeepAliveResult
    response: res.KeepAliveResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        _store(db, request).renew()
        return Reply()


class CreateGameHandler(ServiceHandler):
    _request: req.CreateGameRequest
    _result: api.CreateGameResult
    response: res.CreateGameResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        frame = request.command.frame
        assert frame is not None
        store = _store(db, request)
        return _create(store, request, frame)


class GetGameDataHandler(ServiceHandler):
    _request: req.GetGameDataRequest
    _result: api.GetGameDataResult
    response: res.GetGameDataResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        frame = request.command.frame
        assert frame is not None
        store = _store(db, request)
        game = store.game(_fields(frame).get("GID", ""))
        return _reply(frame, **{**game.fields, "GID": game.gid})


class UpdateGameHandler(ServiceHandler):
    _request: req.UpdateGameRequest
    _result: api.UpdateGameResult
    response: res.UpdateGameResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        frame = request.command.frame
        assert frame is not None
        store = _store(db, request)
        data = _fields(frame)
        game = store.game(data.pop("GID", ""))
        data.pop("IP", None)
        store.update(game, data)
        return Reply()


class EnterGameHandler(ServiceHandler):
    _request: req.EnterGameRequest
    _result: api.EnterGameResult
    response: res.EnterGameResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        frame = request.command.frame
        assert frame is not None
        store = _store(db, request)
        return _player(store, request, frame)


class UpdatePlayerHandler(ServiceHandler):
    _request: req.UpdatePlayerRequest
    _result: api.UpdatePlayerResult
    response: res.UpdatePlayerResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        frame = request.command.frame
        assert frame is not None
        store = _store(db, request)
        return _player(store, request, frame)


class PlayerEnterHandler(ServiceHandler):
    _request: req.PlayerEnterRequest
    _result: api.PlayerEnterResult
    response: res.PlayerEnterResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        frame = request.command.frame
        assert frame is not None
        store = _store(db, request)
        return _player(store, request, frame)


class PlayerLeaveHandler(ServiceHandler):
    _request: req.PlayerLeaveRequest
    _result: api.PlayerLeaveResult
    response: res.PlayerLeaveResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        frame = request.command.frame
        assert frame is not None
        store = _store(db, request)
        return _player(store, request, frame)


class EchoHandler(ServiceHandler):
    _request: req.EchoRequest
    _result: api.EchoResult
    response: res.EchoResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        frame = request.command.frame
        assert frame is not None
        return _reply(
            frame,
            UGID=frame.get("UGID"),
            TYPE=1,
            ERR=0,
            UID=frame.get("UID"),
            IP=request.client_ip,
            PORT=request.client_port,
        )


class PingHandler(ServiceHandler):
    _request: req.PingRequest
    _result: api.PingResult
    response: res.PingResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        frame = request.command.frame
        assert frame is not None
        return _reply(frame)


class HandshakeHandler(ServiceHandler):
    _request: req.HandshakeRequest
    _result: api.HandshakeResult
    response: res.HandshakeResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        frame = request.command.frame
        assert frame is not None
        return _reply(
            frame,
            TIME=int(time.time()),
            activityTimeoutSecs=int(
                runtime_options.get("UNISPY_THEATER_ACTIVITY_TIMEOUT_SECS", "3600")
            ),
            PROT=frame.get("PROT", "2"),
        )


class UserHandler(ServiceHandler):
    _request: req.UserRequest
    _result: api.UserResult
    response: res.UserResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        frame = request.command.frame
        assert frame is not None
        return _reply(frame, CID=frame.get("CID"), NAME=frame.get("NAME"))
