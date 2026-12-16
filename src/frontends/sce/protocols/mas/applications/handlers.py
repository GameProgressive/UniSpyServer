from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class ConnectHandler(CmdHandlerBase):
    _request: requests.ConnectRequest
    _response: responses.ConnectResponse
    _result: results.ConnectResult


class DisconnectHandler(CmdHandlerBase):
    _request: requests.DisconnectRequest
    _response: responses.DisconnectResponse
    _result: results.DisconnectResult


class KeepAliveHandler(CmdHandlerBase):
    _request: requests.KeepAliveRequest
    _response: responses.KeepAliveResponse
    _result: results.KeepAliveResult


class AuthorizeHandler(CmdHandlerBase):
    _request: requests.AuthorizeRequest
    _response: responses.AuthorizeResponse
    _result: results.AuthorizeResult


class EchoHandler(CmdHandlerBase):
    _request: requests.EchoRequest
    _response: responses.EchoResponse
    _result: results.EchoResult


class BeginSessionHandler(CmdHandlerBase):
    _request: requests.BeginSessionRequest
    _response: responses.BeginSessionResponse
    _result: results.BeginSessionResult


class ConfirmSessionHandler(CmdHandlerBase):
    _request: requests.ConfirmSessionRequest
    _response: responses.ConfirmSessionResponse
    _result: results.ConfirmSessionResult


class ServerVersionHandler(CmdHandlerBase):
    _request: requests.ServerVersionRequest
    _response: responses.ServerVersionResponse
    _result: results.ServerVersionResult


class GetMyAddressHandler(CmdHandlerBase):
    _request: requests.GetMyAddressRequest
    _response: responses.GetMyAddressResponse
    _result: results.GetMyAddressResult


class CreateAccountHandler(CmdHandlerBase):
    _request: requests.CreateAccountRequest
    _response: responses.CreateAccountResponse
    _result: results.CreateAccountResult


class LoginHandler(CmdHandlerBase):
    _request: requests.LoginRequest
    _response: responses.LoginResponse
    _result: results.LoginResult


class LogoutHandler(CmdHandlerBase):
    _request: requests.LogoutRequest
    _response: responses.LogoutResponse
    _result: results.LogoutResult


class EndSessionHandler(CmdHandlerBase):
    _request: requests.EndSessionRequest
    _response: responses.EndSessionResponse
    _result: results.EndSessionResult
