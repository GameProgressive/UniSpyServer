from typing import Literal

import core.contracts.gateway as gateway

from . import theater_commands as commands


class RequestBase(gateway.FlatRequest, commands.Command):
    listener: Literal["Theater", "TheaterServer", "TheaterUDP", "TheaterServerUDP"] = (
        "Theater"
    )


class ConnectRequest(commands.ConnectRequest, RequestBase):
    pass


class DisconnectRequest(commands.DisconnectRequest, RequestBase):
    pass


class KeepAliveRequest(commands.KeepAliveRequest, RequestBase):
    pass


class CreateGameRequest(commands.CreateGameRequest, RequestBase):
    pass


class GetGameDataRequest(commands.GetGameDataRequest, RequestBase):
    pass


class UpdateGameRequest(commands.UpdateGameRequest, RequestBase):
    pass


class EnterGameRequest(commands.EnterGameRequest, RequestBase):
    pass


class UpdatePlayerRequest(commands.UpdatePlayerRequest, RequestBase):
    pass


class PlayerEnterRequest(commands.PlayerEnterRequest, RequestBase):
    pass


class PlayerLeaveRequest(commands.PlayerLeaveRequest, RequestBase):
    pass


class EchoRequest(commands.EchoRequest, RequestBase):
    pass


class PingRequest(commands.PingRequest, RequestBase):
    pass


class HandshakeRequest(commands.HandshakeRequest, RequestBase):
    pass


class UserRequest(commands.UserRequest, RequestBase):
    pass
