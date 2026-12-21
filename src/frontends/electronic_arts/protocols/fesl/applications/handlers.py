from frontends.library.passwords import derive, lookup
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


class GetEntitlementsHandler(CmdHandlerBase):
    _request: requests.GetEntitlementsRequest
    _response: responses.GetEntitlementsResponse
    _result: results.GetEntitlementsResult


class GetEntitlementCountHandler(CmdHandlerBase):
    _request: requests.GetEntitlementCountRequest
    _response: responses.GetEntitlementCountResponse
    _result: results.GetEntitlementCountResult


class HelloHandler(CmdHandlerBase):
    _request: requests.HelloRequest
    _response: responses.HelloResponse
    _result: results.HelloResult


class GoodbyeHandler(CmdHandlerBase):
    _request: requests.GoodbyeRequest
    _response: responses.GoodbyeResponse
    _result: results.GoodbyeResult


class GetPingSitesHandler(CmdHandlerBase):
    _request: requests.GetPingSitesRequest
    _response: responses.GetPingSitesResponse
    _result: results.GetPingSitesResult


class GetTelemetryTokenHandler(CmdHandlerBase):
    _request: requests.GetTelemetryTokenRequest
    _response: responses.GetTelemetryTokenResponse
    _result: results.GetTelemetryTokenResult


class LoginHandler(CmdHandlerBase):
    _request: requests.LoginRequest
    _response: responses.LoginResponse
    _result: results.LoginResult

    def _data_operate(self):
        from base64 import b64encode

        frame = self.fields.get("frame")
        if frame and (raw := frame["fields"].pop("password", None)):
            salt = lookup(self)
            if salt == "remote":
                if len(raw) == 6 and raw.isascii() and raw.isdigit():
                    frame["fields"]["password"] = raw
            elif salt:
                data = derive(raw.encode(), salt)
                frame["fields"]["password"] = b64encode(data[16:]).decode()
        super()._data_operate()


class GameSpyPreAuthHandler(CmdHandlerBase):
    _request: requests.GameSpyPreAuthRequest
    _response: responses.GameSpyPreAuthResponse
    _result: results.GameSpyPreAuthResult


class GetPersonasHandler(CmdHandlerBase):
    _request: requests.GetPersonasRequest
    _response: responses.GetPersonasResponse
    _result: results.GetPersonasResult


class LoginPersonaHandler(CmdHandlerBase):
    _request: requests.LoginPersonaRequest
    _response: responses.LoginPersonaResponse
    _result: results.LoginPersonaResult


class GetAccountHandler(CmdHandlerBase):
    _request: requests.GetAccountRequest
    _response: responses.GetAccountResponse
    _result: results.GetAccountResult


class EntitleGameHandler(CmdHandlerBase):
    _request: requests.EntitleGameRequest
    _response: responses.EntitleGameResponse
    _result: results.EntitleGameResult


class EntitleUserHandler(CmdHandlerBase):
    _request: requests.EntitleUserRequest
    _response: responses.EntitleUserResponse
    _result: results.EntitleUserResult
