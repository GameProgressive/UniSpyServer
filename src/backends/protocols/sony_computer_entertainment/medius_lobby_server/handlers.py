"""Medius Lobby Server (MLS) binary gateway."""

import struct
from struct import pack

from sqlalchemy.orm import Session

import core.contracts.sony_computer_entertainment.medius_lobby_server_requests as fnt
from backends.library.abstractions.contracts import DataResponse
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.sony_computer_entertainment.medius import (
    Channel,
    authenticate,
    load,
    token_hash,
)
from core.contracts.sony_computer_entertainment import (
    medius_lobby_server_commands as api,
)
from core.contracts.sony_computer_entertainment.commands import Application, record
from core.contracts.sony_computer_entertainment.commands import Push as Delivery
from core.contracts.sony_computer_entertainment.commands import Reply
from core.contracts.sony_computer_entertainment.medius import fixed
from core.contracts.sony_computer_entertainment.medius_lobby_server import header, reply

from . import data as storage
from . import directory, games, lobby
from . import requests as req
from . import responses as res

_KEYED = {
    0x2B01,
    0x2501,
    0x2D01,
    0x3B01,
    0x2901,
    0x0501,
    0x1501,
    0x4701,
    0xF401,
    0xF301,
    0x8C01,
    0x8E01,
    0x1101,
    0x4C01,
    0x5001,
    0x4E01,
    0x9801,
    0x5401,
    0x7A01,
    0x7E01,
    0x0B04,
    0x3101,
    0x7C01,
    0x9601,
}


def _register(db: Session, channel: Channel) -> list[Delivery]:
    lobby.seed(db, channel.app_id)
    args = {
        "id": channel.connection_id,
        "account": channel.account_id,
        "app": channel.app_id,
        "token": token_hash(channel.access_key),
    }
    # Serialize simultaneous login attempts even before a connection row exists.
    storage.select_mas_accounts(db, args)
    previous = storage.select_mls_connections(db, args)
    if previous and channel.account_id is not None:
        games.leave(db, channel.account_id)
        storage.delete_mls_connections(db, args)
    storage.insert_mls_connections(db, args)
    return [Delivery(connection_id=previous, close=True)] if previous else []


def _close(db: Session, channel: Channel) -> Reply:
    args = {"id": channel.connection_id}
    account = storage.select_mls_connections_close(db, args)
    if account is not None:
        games.leave(db, account)
        storage.delete_mls_connections_close(db, args)
    channel.drop(db)
    return Reply(close=True)


class ServiceHandler(HandlerBase[req.RequestBase]):
    _request: req.RequestBase
    _result: api.Reply
    response: DataResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        reply = self.run(self._session, self._request.data)
        self._result = (
            type(self)
            .__annotations__["_result"]
            .model_validate(reply, from_attributes=True)
        )

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        channel = load(db, request, "mls")
        if not channel.established:
            return Reply(close=True)

        owner = storage.select_mls_connections_handle(db, {"id": channel.connection_id})
        if owner is None or owner != authenticate(
            db, channel.app_id, channel.session_key, channel.access_key
        ):
            return _close(db, channel)
        if request.tag == 11:
            if request.application.malformed or request.application.size < 23:
                return Reply()
            if request.code in _KEYED and (
                request.application.size < 40
                or request.application.key != channel.session_key
            ):
                return Reply()
        try:
            return self.execute(db, request, channel, request.application)
        except struct.error:
            return Reply()

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        raise NotImplementedError


def _messages(items: list[bytes]) -> Reply:
    return Reply(records=[record(10, item) for item in items])


class ConnectHandler(ServiceHandler):
    _request: req.ConnectRequest
    _result: api.ConnectResult
    response: res.ConnectResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        ch = load(db, request, "mls")
        ch.save(db)
        return api.Reply(client_index=ch.client_index, count=ch.count)


class DisconnectHandler(ServiceHandler):
    _request: req.DisconnectRequest
    _result: api.DisconnectResult
    response: res.DisconnectResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        ch = load(db, request, "mls")
        return _close(db, ch)


class KeepAliveHandler(ServiceHandler):
    _request: req.KeepAliveRequest
    _result: api.KeepAliveResult
    response: res.KeepAliveResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        load(db, request, "mls")
        return Reply()


class AuthorizeHandler(ServiceHandler):
    _request: req.AuthorizeRequest
    _result: api.AuthorizeResult
    response: res.AuthorizeResponse

    def run(self, db: Session, request: fnt.RequestBase) -> Reply:
        ch = load(db, request, "mls")
        if ch.established:
            return Reply(close=True)
        ch.established = True
        ch.app_id = request.app_id
        ch.version = request.version
        result = Reply()
        ch.session_key = request.session_key
        ch.access_key = request.access_key
        ch.account_id = authenticate(db, ch.app_id, ch.session_key, ch.access_key)
        if ch.account_id is None:
            return _close(db, ch)
        result.deliveries = _register(db, ch)
        ch.save(db)
        return result


class EchoHandler(ServiceHandler):
    _request: req.EchoRequest
    _result: api.EchoResult
    response: res.EchoResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return Reply(records=[record(5, request.payload)])


class EndSessionHandler(ServiceHandler):
    _request: req.EndSessionRequest
    _result: api.EndSessionResult
    response: res.EndSessionResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        result = _close(db, ch)
        result.records = [record(10, reply(payload, 1537))]
        return result


class LogoutHandler(ServiceHandler):
    _request: req.LogoutRequest
    _result: api.LogoutResult
    response: res.LogoutResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        result = _close(db, ch)
        result.records = [record(10, reply(payload, 5633))]
        return result


class ChatHandler(ServiceHandler):
    _request: req.ChatRequest
    _result: api.ChatResult
    response: res.ChatResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return Reply(deliveries=lobby.chat(db, ch, payload))


class ListChannelsHandler(ServiceHandler):
    _request: req.ListChannelsRequest
    _result: api.ListChannelsResult
    response: res.ListChannelsResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages(lobby.listing(db, ch, payload, False))


class ListChannelsExtraHandler(ServiceHandler):
    _request: req.ListChannelsExtraRequest
    _result: api.ListChannelsExtraResult
    response: res.ListChannelsExtraResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages(lobby.listing(db, ch, payload, True))


class JoinChannelHandler(ServiceHandler):
    _request: req.JoinChannelRequest
    _result: api.JoinChannelResult
    response: res.JoinChannelResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages([lobby.join(db, ch, payload)])


class ListPlayersHandler(ServiceHandler):
    _request: req.ListPlayersRequest
    _result: api.ListPlayersResult
    response: res.ListPlayersResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages(lobby.players(db, ch, payload, False))


class ListPlayersExtraHandler(ServiceHandler):
    _request: req.ListPlayersExtraRequest
    _result: api.ListPlayersExtraResult
    response: res.ListPlayersExtraResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages(lobby.players(db, ch, payload, True))


class CreateGameHandler(ServiceHandler):
    _request: req.CreateGameRequest
    _result: api.CreateGameResult
    response: res.CreateGameResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages([games.create(db, ch, payload)])


class JoinGameHandler(ServiceHandler):
    _request: req.JoinGameRequest
    _result: api.JoinGameResult
    response: res.JoinGameResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages([games.join(db, ch, payload)])

    def _data_operate(self) -> None:
        request = self._request.data
        if not request.envelope_lookup:
            return super()._data_operate()
        db = self._session
        ch = load(db, request, "mls")
        world = request.application.world
        salt = ""
        if ch.established and ch.account_id is not None:
            rows = storage.select_mls_game_worlds_join(
                db, {"app": ch.app_id, "world": world, "account": ch.account_id}
            )
            salt = next(
                (
                    r.grant_envelope
                    for r in rows
                    if r.world_id == world and r.game_password
                ),
                "",
            )
        self._result = api.JoinGameResult(grant_envelope=salt)


class ReportGameHandler(ServiceHandler):
    _request: req.ReportGameRequest
    _result: api.ReportGameResult
    response: res.ReportGameResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        games.report(db, ch, payload)
        return Reply()


class ListGamesHandler(ServiceHandler):
    _request: req.ListGamesRequest
    _result: api.ListGamesResult
    response: res.ListGamesResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages(games.listing(db, ch, payload, False))


class ListGamesExtraHandler(ServiceHandler):
    _request: req.ListGamesExtraRequest
    _result: api.ListGamesExtraResult
    response: res.ListGamesExtraResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages(games.listing(db, ch, payload, True))


class CreateClanHandler(ServiceHandler):
    _request: req.CreateClanRequest
    _result: api.CreateClanResult
    response: res.CreateClanResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages([directory.clan(db, ch, 0x5401, payload)])


class GetMyClanHandler(ServiceHandler):
    _request: req.GetMyClanRequest
    _result: api.GetMyClanResult
    response: res.GetMyClanResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages([directory.clan(db, ch, 0x7C01, payload)])


class GetClanHandler(ServiceHandler):
    _request: req.GetClanRequest
    _result: api.GetClanResult
    response: res.GetClanResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages([directory.clan(db, ch, 0xDA01, payload)])


class GetPlayerHandler(ServiceHandler):
    _request: req.GetPlayerRequest
    _result: api.GetPlayerResult
    response: res.GetPlayerResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages(directory.player(db, ch, payload))


class ServerVersionHandler(ServiceHandler):
    _request: req.ServerVersionRequest
    _result: api.ServerVersionResult
    response: res.ServerVersionResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages(directory.version(db, ch, payload))


class LocationsHandler(ServiceHandler):
    _request: req.LocationsRequest
    _result: api.LocationsResult
    response: res.LocationsResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages(directory.locations(db, ch, payload))


class GetPolicyHandler(ServiceHandler):
    _request: req.GetPolicyRequest
    _result: api.GetPolicyResult
    response: res.GetPolicyResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages(directory.policy(db, ch, payload))


class FilterTextHandler(ServiceHandler):
    _request: req.FilterTextRequest
    _result: api.FilterTextResult
    response: res.FilterTextResponse

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages(
            [header(payload, 39169) + fixed(payload.name, 64) + bytes(7)]
            if payload.size >= 110
            else []
        )


class Directory8E01Handler(ServiceHandler):
    _request: req.Directory8E01Request
    _result: api.Directory8E01Result
    response: res.Directory8E01Response

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages([reply(payload, 0x8F01)])


class Directory9601Handler(ServiceHandler):
    _request: req.Directory9601Request
    _result: api.Directory9601Result
    response: res.Directory9601Response

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages([reply(payload, 0x9701)])


class Directory1101Handler(ServiceHandler):
    _request: req.Directory1101Request
    _result: api.Directory1101Result
    response: res.Directory1101Response

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages([reply(payload, 0x1201)])


class Directory0B04Handler(ServiceHandler):
    _request: req.Directory0B04Request
    _result: api.Directory0B04Result
    response: res.Directory0B04Response

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages([reply(payload, 0x0C04)])


class Directory5001Handler(ServiceHandler):
    _request: req.Directory5001Request
    _result: api.Directory5001Result
    response: res.Directory5001Response

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages([reply(payload, 0x5101)])


class Directory4E01Handler(ServiceHandler):
    _request: req.Directory4E01Request
    _result: api.Directory4E01Result
    response: res.Directory4E01Response

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages([reply(payload, 0x4F01)])


class DirectoryD601Handler(ServiceHandler):
    _request: req.DirectoryD601Request
    _result: api.DirectoryD601Result
    response: res.DirectoryD601Response

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages(directory.empty_list(0xD601, payload))


class Directory0F04Handler(ServiceHandler):
    _request: req.Directory0F04Request
    _result: api.Directory0F04Result
    response: res.Directory0F04Response

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages(directory.empty_list(0x0F04, payload))


class Directory6401Handler(ServiceHandler):
    _request: req.Directory6401Request
    _result: api.Directory6401Result
    response: res.Directory6401Response

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages(directory.empty_list(0x6401, payload))


class Directory7A01Handler(ServiceHandler):
    _request: req.Directory7A01Request
    _result: api.Directory7A01Result
    response: res.Directory7A01Response

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages(directory.empty_list(0x7A01, payload))


class Directory7E01Handler(ServiceHandler):
    _request: req.Directory7E01Request
    _result: api.Directory7E01Result
    response: res.Directory7E01Response

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages(directory.empty_list(0x7E01, payload))


class Directory4C01Handler(ServiceHandler):
    _request: req.Directory4C01Request
    _result: api.Directory4C01Result
    response: res.Directory4C01Response

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages(directory.empty_list(0x4C01, payload))


class DirectoryD201Handler(ServiceHandler):
    _request: req.DirectoryD201Request
    _result: api.DirectoryD201Result
    response: res.DirectoryD201Response

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages([header(payload, 54017) + pack("<40xii", 1, 1)])


class Directory0D04Handler(ServiceHandler):
    _request: req.Directory0D04Request
    _result: api.Directory0D04Result
    response: res.Directory0D04Response

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages(
            [reply(payload, 3588, 0, payload.content + bytes(400))]
            if payload.size >= 30
            else []
        )


class DirectoryF101Handler(ServiceHandler):
    _request: req.DirectoryF101Request
    _result: api.DirectoryF101Result
    response: res.DirectoryF101Response

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages(
            [reply(payload, 61953, 1, bytes(8))] if payload.size >= 30 else []
        )


class Directory1204Handler(ServiceHandler):
    _request: req.Directory1204Request
    _result: api.Directory1204Result
    response: res.Directory1204Response

    def execute(
        self, db: Session, request: fnt.RequestBase, ch: Channel, payload: Application
    ) -> Reply:
        return _messages(
            [reply(payload, 4868, 0, payload.content)] if payload.size >= 50 else []
        )
