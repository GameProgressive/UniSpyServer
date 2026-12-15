from typing import Literal

import core.contracts.ea.theater_commands as commands
import core.contracts.gateway as gateway


class RequestBase(gateway.Request):
    command: commands.Command
    listener: Literal["Theater", "TheaterServer", "TheaterUDP", "TheaterServerUDP"] = (
        "Theater"
    )


class ConnectRequest(RequestBase):
    command: commands.ConnectRequest


class DisconnectRequest(RequestBase):
    command: commands.DisconnectRequest


class KeepAliveRequest(RequestBase):
    command: commands.KeepAliveRequest


class CreateGameRequest(RequestBase):
    command: commands.CreateGameRequest


class GetGameDataRequest(RequestBase):
    command: commands.GetGameDataRequest


class UpdateGameRequest(RequestBase):
    command: commands.UpdateGameRequest


class EnterGameRequest(RequestBase):
    command: commands.EnterGameRequest


class UpdatePlayerRequest(RequestBase):
    command: commands.UpdatePlayerRequest


class PlayerEnterRequest(RequestBase):
    command: commands.PlayerEnterRequest


class PlayerLeaveRequest(RequestBase):
    command: commands.PlayerLeaveRequest


class EchoRequest(RequestBase):
    command: commands.EchoRequest


class PingRequest(RequestBase):
    command: commands.PingRequest


class HandshakeRequest(RequestBase):
    command: commands.HandshakeRequest


class UserRequest(RequestBase):
    command: commands.UserRequest
