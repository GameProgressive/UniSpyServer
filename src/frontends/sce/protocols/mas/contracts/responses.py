from ..abstractions.contracts import ResponseBase
from . import results


class ConnectResponse(ResponseBase):
    model = results.ConnectResult


class DisconnectResponse(ResponseBase):
    model = results.DisconnectResult


class KeepAliveResponse(ResponseBase):
    model = results.KeepAliveResult


class AuthorizeResponse(ResponseBase):
    model = results.AuthorizeResult


class EchoResponse(ResponseBase):
    model = results.EchoResult


class BeginSessionResponse(ResponseBase):
    model = results.BeginSessionResult


class ConfirmSessionResponse(ResponseBase):
    model = results.ConfirmSessionResult


class ServerVersionResponse(ResponseBase):
    model = results.ServerVersionResult


class GetMyAddressResponse(ResponseBase):
    model = results.GetMyAddressResult


class CreateAccountResponse(ResponseBase):
    model = results.CreateAccountResult


class LoginResponse(ResponseBase):
    model = results.LoginResult


class LogoutResponse(ResponseBase):
    model = results.LogoutResult


class EndSessionResponse(ResponseBase):
    model = results.EndSessionResult
