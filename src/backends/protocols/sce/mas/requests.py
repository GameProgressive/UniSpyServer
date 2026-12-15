from typing import Literal

from fastapi import HTTPException

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request
from core.contracts.sce import mas_commands as api


class Packet(Request):
    data: api.Command
    listener: Literal["MAS"] = "MAS"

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


class AuthorizeRequest(Packet):
    data: api.AuthorizeRequest


class EchoRequest(Packet):
    data: api.EchoRequest


class BeginSessionRequest(Packet):
    data: api.BeginSessionRequest


class ConfirmSessionRequest(Packet):
    data: api.ConfirmSessionRequest


class ServerVersionRequest(Packet):
    data: api.ServerVersionRequest


class GetMyAddressRequest(Packet):
    data: api.GetMyAddressRequest


class CreateAccountRequest(Packet):
    data: api.CreateAccountRequest


class LoginRequest(Packet):
    data: api.LoginRequest


class LogoutRequest(Packet):
    data: api.LogoutRequest


class EndSessionRequest(Packet):
    data: api.EndSessionRequest
