from fastapi import HTTPException

import backends.library.abstractions.contracts as lib
import core.contracts.sony_computer_entertainment.medius_authentication_server_commands as commands
import core.contracts.sony_computer_entertainment.medius_authentication_server_requests as fnt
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


class AuthorizeRequest(RequestBase):
    data: fnt.AuthorizeRequest


class EchoRequest(RequestBase):
    data: fnt.EchoRequest


class BeginSessionRequest(RequestBase):
    data: fnt.BeginSessionRequest


class ConfirmSessionRequest(RequestBase):
    data: fnt.ConfirmSessionRequest


class ServerVersionRequest(RequestBase):
    data: fnt.ServerVersionRequest


class GetMyAddressRequest(RequestBase):
    data: fnt.GetMyAddressRequest


class CreateAccountRequest(RequestBase):
    data: fnt.CreateAccountRequest


class LoginRequest(RequestBase):
    data: fnt.LoginRequest


class LogoutRequest(RequestBase):
    data: fnt.LogoutRequest


class EndSessionRequest(RequestBase):
    data: fnt.EndSessionRequest
