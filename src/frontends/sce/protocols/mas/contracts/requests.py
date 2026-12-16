import core.contracts.sce.mas_commands as fnt

from ..abstractions.contracts import RequestBase


class ConnectRequest(RequestBase):
    model = fnt.ConnectRequest


class DisconnectRequest(RequestBase):
    model = fnt.DisconnectRequest


class KeepAliveRequest(RequestBase):
    model = fnt.KeepAliveRequest


class AuthorizeRequest(RequestBase):
    model = fnt.AuthorizeRequest


class EchoRequest(RequestBase):
    model = fnt.EchoRequest


class BeginSessionRequest(RequestBase):
    model = fnt.BeginSessionRequest


class ConfirmSessionRequest(RequestBase):
    model = fnt.ConfirmSessionRequest


class ServerVersionRequest(RequestBase):
    model = fnt.ServerVersionRequest


class GetMyAddressRequest(RequestBase):
    model = fnt.GetMyAddressRequest


class CreateAccountRequest(RequestBase):
    model = fnt.CreateAccountRequest


class LoginRequest(RequestBase):
    model = fnt.LoginRequest


class LogoutRequest(RequestBase):
    model = fnt.LogoutRequest


class EndSessionRequest(RequestBase):
    model = fnt.EndSessionRequest
