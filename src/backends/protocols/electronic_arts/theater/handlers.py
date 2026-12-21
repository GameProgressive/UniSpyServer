"""EA Theater discovery, game state and host notification."""

from backends.services import client_sessions as shared
from sqlalchemy.orm import Session

import core.contracts.electronic_arts.theater_requests as fnt
from backends.library.abstractions.contracts import DataResponse
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.electronic_arts import theater_commands as api
from core.contracts.electronic_arts.commands import Reply
from core.settings import runtime_options

from . import requests as req
from . import responses as res
from .data import Store


def _create(store: Store, request: fnt.RequestBase) -> Reply:
    data = dict(request.attributes)
    data["IP"] = request.client_ip
    if not data.get("EKEY") or not data.get("SECRET"):
        raise ValueError("Missing prepared Theater keys")
    game = store.create(data)
    return Reply(game=dict(gid=game.gid, fields=data))


def _store(db: Session, request: fnt.RequestBase) -> Store:
    timeout = int(runtime_options.get("UNISPY_THEATER_ACTIVITY_TIMEOUT_SECS", "3600"))
    if not 1 <= timeout <= 86400:
        raise ValueError("Invalid Theater timeout")
    return Store(db, request.connection_id, timeout)


def _player(store: Store, request: fnt.RequestBase) -> Reply:
    if request.operation != "PlayerLeave":
        store.admission()
    game = store.game(request.game_id)
    pid = request.player_id
    data = dict(request.attributes)
    data.update(
        GID=str(game.gid), PID=pid, IP=request.client_ip, PORT=str(request.client_port)
    )
    store.player(game, pid, request.operation, data)
    if request.operation == "EnterGame":
        return Reply(
            game=dict(gid=game.gid, fields=game.fields), player=data, owner=game.owner
        )
    if request.operation == "UpdatePlayer":
        return Reply()
    return Reply(values={"player_id": pid})


class ServiceHandler(HandlerBase[req.RequestBase]):
    _request: req.RequestBase
    _result: Reply
    response: DataResponse

    def _request_check(self) -> None:
        self._request.check()
        if isinstance(self, (UserHandler, EnterGameHandler, UpdatePlayerHandler)):
            shared.require_user()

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
        store = _store(db, request)
        return _create(store, request)


class GetGameDataHandler(ServiceHandler):
    _request: req.GetGameDataRequest
    _result: api.GetGameDataResult
    response: res.GetGameDataResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        store = _store(db, request)
        game = store.game(request.game_id)
        return Reply(game=dict(gid=game.gid, fields=game.fields))


class UpdateGameHandler(ServiceHandler):
    _request: req.UpdateGameRequest
    _result: api.UpdateGameResult
    response: res.UpdateGameResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        store = _store(db, request)
        data = dict(request.attributes)
        game = store.game(request.game_id)
        data.pop("IP", None)
        store.update(game, data)
        return Reply()


class EnterGameHandler(ServiceHandler):
    _request: req.EnterGameRequest
    _result: api.EnterGameResult
    response: res.EnterGameResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        store = _store(db, request)
        return _player(store, request)


class UpdatePlayerHandler(ServiceHandler):
    _request: req.UpdatePlayerRequest
    _result: api.UpdatePlayerResult
    response: res.UpdatePlayerResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        store = _store(db, request)
        return _player(store, request)


class PlayerEnterHandler(ServiceHandler):
    _request: req.PlayerEnterRequest
    _result: api.PlayerEnterResult
    response: res.PlayerEnterResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        store = _store(db, request)
        return _player(store, request)


class PlayerLeaveHandler(ServiceHandler):
    _request: req.PlayerLeaveRequest
    _result: api.PlayerLeaveResult
    response: res.PlayerLeaveResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        store = _store(db, request)
        return _player(store, request)


class EchoHandler(ServiceHandler):
    _request: req.EchoRequest
    _result: api.EchoResult
    response: res.EchoResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return Reply(values={"ip": request.client_ip, "port": request.client_port})


class PingHandler(ServiceHandler):
    _request: req.PingRequest
    _result: api.PingResult
    response: res.PingResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return Reply(values={})


class HandshakeHandler(ServiceHandler):
    _request: req.HandshakeRequest
    _result: api.HandshakeResult
    response: res.HandshakeResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return Reply(
            values={
                "timeout": int(
                    runtime_options.get("UNISPY_THEATER_ACTIVITY_TIMEOUT_SECS", "3600")
                )
            }
        )


class UserHandler(ServiceHandler):
    _request: req.UserRequest
    _result: api.UserResult
    response: res.UserResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        return Reply(values={})
