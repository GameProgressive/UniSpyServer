from ..abstractions.contracts import ResponseBase
from . import results


class ConnectResponse(ResponseBase):
    model = results.ConnectResult


class DisconnectResponse(ResponseBase):
    model = results.DisconnectResult


class KeepAliveResponse(ResponseBase):
    model = results.KeepAliveResult


class GetEntitlementsResponse(ResponseBase):
    model = results.GetEntitlementsResult


class GetEntitlementCountResponse(ResponseBase):
    model = results.GetEntitlementCountResult


class HelloResponse(ResponseBase):
    model = results.HelloResult


class GoodbyeResponse(ResponseBase):
    model = results.GoodbyeResult


class GetPingSitesResponse(ResponseBase):
    model = results.GetPingSitesResult


class GetTelemetryTokenResponse(ResponseBase):
    model = results.GetTelemetryTokenResult


class LoginResponse(ResponseBase):
    model = results.LoginResult


class GameSpyPreAuthResponse(ResponseBase):
    model = results.GameSpyPreAuthResult


class GetPersonasResponse(ResponseBase):
    model = results.GetPersonasResult


class LoginPersonaResponse(ResponseBase):
    model = results.LoginPersonaResult


class GetAccountResponse(ResponseBase):
    model = results.GetAccountResult


class EntitleGameResponse(ResponseBase):
    model = results.EntitleGameResult


class EntitleUserResponse(ResponseBase):
    model = results.EntitleUserResult
