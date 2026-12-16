import core.contracts.ea.fesl_commands as fnt

from ..abstractions.contracts import RequestBase


class ConnectRequest(RequestBase):
    model = fnt.ConnectRequest


class DisconnectRequest(RequestBase):
    model = fnt.DisconnectRequest


class KeepAliveRequest(RequestBase):
    model = fnt.KeepAliveRequest


class GetEntitlementsRequest(RequestBase):
    model = fnt.GetEntitlementsRequest


class GetEntitlementCountRequest(RequestBase):
    model = fnt.GetEntitlementCountRequest


class HelloRequest(RequestBase):
    model = fnt.HelloRequest


class GoodbyeRequest(RequestBase):
    model = fnt.GoodbyeRequest


class GetPingSitesRequest(RequestBase):
    model = fnt.GetPingSitesRequest


class GetTelemetryTokenRequest(RequestBase):
    model = fnt.GetTelemetryTokenRequest


class LoginRequest(RequestBase):
    model = fnt.LoginRequest


class GameSpyPreAuthRequest(RequestBase):
    model = fnt.GameSpyPreAuthRequest


class GetPersonasRequest(RequestBase):
    model = fnt.GetPersonasRequest


class LoginPersonaRequest(RequestBase):
    model = fnt.LoginPersonaRequest


class GetAccountRequest(RequestBase):
    model = fnt.GetAccountRequest


class EntitleGameRequest(RequestBase):
    model = fnt.EntitleGameRequest


class EntitleUserRequest(RequestBase):
    model = fnt.EntitleUserRequest
