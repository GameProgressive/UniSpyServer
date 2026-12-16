from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class ConnectHandler(CmdHandlerBase):
    request_type = requests.ConnectRequest
    response_type = responses.ConnectResponse
    _result: results.ConnectResult


class DisconnectHandler(CmdHandlerBase):
    request_type = requests.DisconnectRequest
    response_type = responses.DisconnectResponse
    _result: results.DisconnectResult


class KeepAliveHandler(CmdHandlerBase):
    request_type = requests.KeepAliveRequest
    response_type = responses.KeepAliveResponse
    _result: results.KeepAliveResult


class AuthorizeHandler(CmdHandlerBase):
    request_type = requests.AuthorizeRequest
    response_type = responses.AuthorizeResponse
    _result: results.AuthorizeResult


class EchoHandler(CmdHandlerBase):
    request_type = requests.EchoRequest
    response_type = responses.EchoResponse
    _result: results.EchoResult


class BeginSessionHandler(CmdHandlerBase):
    request_type = requests.BeginSessionRequest
    response_type = responses.BeginSessionResponse
    _result: results.BeginSessionResult


class ConfirmSessionHandler(CmdHandlerBase):
    request_type = requests.ConfirmSessionRequest
    response_type = responses.ConfirmSessionResponse
    _result: results.ConfirmSessionResult


class ServerVersionHandler(CmdHandlerBase):
    request_type = requests.ServerVersionRequest
    response_type = responses.ServerVersionResponse
    _result: results.ServerVersionResult


class GetMyAddressHandler(CmdHandlerBase):
    request_type = requests.GetMyAddressRequest
    response_type = responses.GetMyAddressResponse
    _result: results.GetMyAddressResult


class CreateAccountHandler(CmdHandlerBase):
    request_type = requests.CreateAccountRequest
    response_type = responses.CreateAccountResponse
    _result: results.CreateAccountResult


class LoginHandler(CmdHandlerBase):
    request_type = requests.LoginRequest
    response_type = responses.LoginResponse
    _result: results.LoginResult


class LogoutHandler(CmdHandlerBase):
    request_type = requests.LogoutRequest
    response_type = responses.LogoutResponse
    _result: results.LogoutResult


class EndSessionHandler(CmdHandlerBase):
    request_type = requests.EndSessionRequest
    response_type = responses.EndSessionResponse
    _result: results.EndSessionResult
