import core.contracts.ea.theater_commands as fnt

from ..abstractions.contracts import RequestBase


class ConnectRequest(RequestBase):
    model = fnt.ConnectRequest


class DisconnectRequest(RequestBase):
    model = fnt.DisconnectRequest


class KeepAliveRequest(RequestBase):
    model = fnt.KeepAliveRequest


class CreateGameRequest(RequestBase):
    model = fnt.CreateGameRequest


class GetGameDataRequest(RequestBase):
    model = fnt.GetGameDataRequest


class UpdateGameRequest(RequestBase):
    model = fnt.UpdateGameRequest


class EnterGameRequest(RequestBase):
    model = fnt.EnterGameRequest


class UpdatePlayerRequest(RequestBase):
    model = fnt.UpdatePlayerRequest


class PlayerEnterRequest(RequestBase):
    model = fnt.PlayerEnterRequest


class PlayerLeaveRequest(RequestBase):
    model = fnt.PlayerLeaveRequest


class EchoRequest(RequestBase):
    model = fnt.EchoRequest


class PingRequest(RequestBase):
    model = fnt.PingRequest


class HandshakeRequest(RequestBase):
    model = fnt.HandshakeRequest


class UserRequest(RequestBase):
    model = fnt.UserRequest
