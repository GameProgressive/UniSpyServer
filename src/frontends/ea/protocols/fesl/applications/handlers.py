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


class GetEntitlementsHandler(CmdHandlerBase):
    request_type = requests.GetEntitlementsRequest
    response_type = responses.GetEntitlementsResponse
    _result: results.GetEntitlementsResult


class GetEntitlementCountHandler(CmdHandlerBase):
    request_type = requests.GetEntitlementCountRequest
    response_type = responses.GetEntitlementCountResponse
    _result: results.GetEntitlementCountResult


class HelloHandler(CmdHandlerBase):
    request_type = requests.HelloRequest
    response_type = responses.HelloResponse
    _result: results.HelloResult


class GoodbyeHandler(CmdHandlerBase):
    request_type = requests.GoodbyeRequest
    response_type = responses.GoodbyeResponse
    _result: results.GoodbyeResult


class GetPingSitesHandler(CmdHandlerBase):
    request_type = requests.GetPingSitesRequest
    response_type = responses.GetPingSitesResponse
    _result: results.GetPingSitesResult


class GetTelemetryTokenHandler(CmdHandlerBase):
    request_type = requests.GetTelemetryTokenRequest
    response_type = responses.GetTelemetryTokenResponse
    _result: results.GetTelemetryTokenResult


class LoginHandler(CmdHandlerBase):
    request_type = requests.LoginRequest
    response_type = responses.LoginResponse
    _result: results.LoginResult


class GameSpyPreAuthHandler(CmdHandlerBase):
    request_type = requests.GameSpyPreAuthRequest
    response_type = responses.GameSpyPreAuthResponse
    _result: results.GameSpyPreAuthResult


class GetPersonasHandler(CmdHandlerBase):
    request_type = requests.GetPersonasRequest
    response_type = responses.GetPersonasResponse
    _result: results.GetPersonasResult


class LoginPersonaHandler(CmdHandlerBase):
    request_type = requests.LoginPersonaRequest
    response_type = responses.LoginPersonaResponse
    _result: results.LoginPersonaResult


class GetAccountHandler(CmdHandlerBase):
    request_type = requests.GetAccountRequest
    response_type = responses.GetAccountResponse
    _result: results.GetAccountResult


class EntitleGameHandler(CmdHandlerBase):
    request_type = requests.EntitleGameRequest
    response_type = responses.EntitleGameResponse
    _result: results.EntitleGameResult


class EntitleUserHandler(CmdHandlerBase):
    request_type = requests.EntitleUserRequest
    response_type = responses.EntitleUserResponse
    _result: results.EntitleUserResult
