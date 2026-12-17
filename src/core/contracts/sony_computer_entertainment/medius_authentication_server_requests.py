from typing import Literal

import core.contracts.gateway as gateway

from . import medius_authentication_server_commands as commands


class RequestBase(gateway.Request):
    command: commands.Command
    listener: Literal["MAS"] = "MAS"


class ConnectRequest(RequestBase):
    command: commands.ConnectRequest


class DisconnectRequest(RequestBase):
    command: commands.DisconnectRequest


class KeepAliveRequest(RequestBase):
    command: commands.KeepAliveRequest


class AuthorizeRequest(RequestBase):
    command: commands.AuthorizeRequest


class EchoRequest(RequestBase):
    command: commands.EchoRequest


class BeginSessionRequest(RequestBase):
    command: commands.BeginSessionRequest


class ConfirmSessionRequest(RequestBase):
    command: commands.ConfirmSessionRequest


class ServerVersionRequest(RequestBase):
    command: commands.ServerVersionRequest


class GetMyAddressRequest(RequestBase):
    command: commands.GetMyAddressRequest


class CreateAccountRequest(RequestBase):
    command: commands.CreateAccountRequest


class LoginRequest(RequestBase):
    command: commands.LoginRequest


class LogoutRequest(RequestBase):
    command: commands.LogoutRequest


class EndSessionRequest(RequestBase):
    command: commands.EndSessionRequest
