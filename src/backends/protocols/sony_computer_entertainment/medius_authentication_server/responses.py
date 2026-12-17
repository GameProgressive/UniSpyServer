from backends.library.abstractions.contracts import DataResponse
from core.contracts.sony_computer_entertainment import (
    medius_authentication_server_commands as api,
)


class ConnectResponse(DataResponse):
    result: api.ConnectResult


class DisconnectResponse(DataResponse):
    result: api.DisconnectResult


class KeepAliveResponse(DataResponse):
    result: api.KeepAliveResult


class AuthorizeResponse(DataResponse):
    result: api.AuthorizeResult


class EchoResponse(DataResponse):
    result: api.EchoResult


class BeginSessionResponse(DataResponse):
    result: api.BeginSessionResult


class ConfirmSessionResponse(DataResponse):
    result: api.ConfirmSessionResult


class ServerVersionResponse(DataResponse):
    result: api.ServerVersionResult


class GetMyAddressResponse(DataResponse):
    result: api.GetMyAddressResult


class CreateAccountResponse(DataResponse):
    result: api.CreateAccountResult


class LoginResponse(DataResponse):
    result: api.LoginResult


class LogoutResponse(DataResponse):
    result: api.LogoutResult


class EndSessionResponse(DataResponse):
    result: api.EndSessionResult
