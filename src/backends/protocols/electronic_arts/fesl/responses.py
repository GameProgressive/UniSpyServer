from backends.library.abstractions.contracts import DataResponse
from core.contracts.electronic_arts import fesl_commands as api


class ConnectResponse(DataResponse):
    result: api.ConnectResult


class DisconnectResponse(DataResponse):
    result: api.DisconnectResult


class KeepAliveResponse(DataResponse):
    result: api.KeepAliveResult


class GetEntitlementsResponse(DataResponse):
    result: api.GetEntitlementsResult


class GetEntitlementCountResponse(DataResponse):
    result: api.GetEntitlementCountResult


class HelloResponse(DataResponse):
    result: api.HelloResult


class GoodbyeResponse(DataResponse):
    result: api.GoodbyeResult


class GetPingSitesResponse(DataResponse):
    result: api.GetPingSitesResult


class GetTelemetryTokenResponse(DataResponse):
    result: api.GetTelemetryTokenResult


class LoginResponse(DataResponse):
    result: api.LoginResult


class GameSpyPreAuthResponse(DataResponse):
    result: api.GameSpyPreAuthResult


class GetPersonasResponse(DataResponse):
    result: api.GetPersonasResult


class LoginPersonaResponse(DataResponse):
    result: api.LoginPersonaResult


class GetAccountResponse(DataResponse):
    result: api.GetAccountResult


class EntitleGameResponse(DataResponse):
    result: api.EntitleGameResult


class EntitleUserResponse(DataResponse):
    result: api.EntitleUserResult
