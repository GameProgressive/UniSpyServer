from typing import Literal

import core.contracts.gateway as gateway

from . import medius_authentication_server_commands as commands


class RequestBase(gateway.FlatRequest, commands.Command):
    listener: Literal["MAS"] = "MAS"


class ConnectRequest(commands.ConnectRequest, RequestBase):
    pass


class DisconnectRequest(commands.DisconnectRequest, RequestBase):
    pass


class KeepAliveRequest(commands.KeepAliveRequest, RequestBase):
    pass


class AuthorizeRequest(commands.AuthorizeRequest, RequestBase):
    pass


class EchoRequest(commands.EchoRequest, RequestBase):
    pass


class BeginSessionRequest(commands.BeginSessionRequest, RequestBase):
    pass


class ConfirmSessionRequest(commands.ConfirmSessionRequest, RequestBase):
    pass


class ServerVersionRequest(commands.ServerVersionRequest, RequestBase):
    pass


class GetMyAddressRequest(commands.GetMyAddressRequest, RequestBase):
    pass


class CreateAccountRequest(commands.CreateAccountRequest, RequestBase):
    pass


class LoginRequest(commands.LoginRequest, RequestBase):
    pass


class LogoutRequest(commands.LogoutRequest, RequestBase):
    pass


class EndSessionRequest(commands.EndSessionRequest, RequestBase):
    pass
