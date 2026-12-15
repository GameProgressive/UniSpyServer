from typing import Literal

from fastapi import HTTPException

from backends.library.abstractions.rpc import validate_packet
from core.contracts.ea import theater_commands as api
from core.contracts.gateway import Request


class Packet(Request):
    data: api.Command
    listener: Literal["Theater", "TheaterServer", "TheaterUDP", "TheaterServerUDP"] = (
        "Theater"
    )

    def check(self) -> None:
        validate_packet(self.listener, self)
        if self.body or self.data.operation != api.identify(
            self.method, self.path, self.data
        ):
            raise HTTPException(400, "Command does not match request")


class ConnectRequest(Packet):
    data: api.ConnectRequest


class DisconnectRequest(Packet):
    data: api.DisconnectRequest


class KeepAliveRequest(Packet):
    data: api.KeepAliveRequest


class CreateGameRequest(Packet):
    data: api.CreateGameRequest


class GetGameDataRequest(Packet):
    data: api.GetGameDataRequest


class UpdateGameRequest(Packet):
    data: api.UpdateGameRequest


class EnterGameRequest(Packet):
    data: api.EnterGameRequest


class UpdatePlayerRequest(Packet):
    data: api.UpdatePlayerRequest


class PlayerEnterRequest(Packet):
    data: api.PlayerEnterRequest


class PlayerLeaveRequest(Packet):
    data: api.PlayerLeaveRequest


class EchoRequest(Packet):
    data: api.EchoRequest


class PingRequest(Packet):
    data: api.PingRequest


class HandshakeRequest(Packet):
    data: api.HandshakeRequest


class UserRequest(Packet):
    data: api.UserRequest
