from fastapi import HTTPException

import backends.library.abstractions.contracts as lib
import core.contracts.electronic_arts.theater_commands as commands
import core.contracts.electronic_arts.theater_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.RequestBase

    def check(self) -> None:
        packet = self.data
        validate_packet(packet.listener, packet)
        if packet.body or packet.command.operation != commands.identify(
            packet.method, packet.path, packet.command
        ):
            raise HTTPException(400, "Command does not match request")


class ConnectRequest(RequestBase):
    data: fnt.ConnectRequest


class DisconnectRequest(RequestBase):
    data: fnt.DisconnectRequest


class KeepAliveRequest(RequestBase):
    data: fnt.KeepAliveRequest


class CreateGameRequest(RequestBase):
    data: fnt.CreateGameRequest


class GetGameDataRequest(RequestBase):
    data: fnt.GetGameDataRequest


class UpdateGameRequest(RequestBase):
    data: fnt.UpdateGameRequest


class EnterGameRequest(RequestBase):
    data: fnt.EnterGameRequest


class UpdatePlayerRequest(RequestBase):
    data: fnt.UpdatePlayerRequest


class PlayerEnterRequest(RequestBase):
    data: fnt.PlayerEnterRequest


class PlayerLeaveRequest(RequestBase):
    data: fnt.PlayerLeaveRequest


class EchoRequest(RequestBase):
    data: fnt.EchoRequest


class PingRequest(RequestBase):
    data: fnt.PingRequest


class HandshakeRequest(RequestBase):
    data: fnt.HandshakeRequest


class UserRequest(RequestBase):
    data: fnt.UserRequest
