from typing import Literal

import core.contracts.gateway as gateway

from . import fesl_commands as commands


class RequestBase(gateway.FlatRequest, commands.Command):
    listener: Literal["FESL", "FESLServer"] = "FESL"


class ConnectRequest(commands.ConnectRequest, RequestBase):
    pass


class DisconnectRequest(commands.DisconnectRequest, RequestBase):
    pass


class KeepAliveRequest(commands.KeepAliveRequest, RequestBase):
    pass


class GetEntitlementsRequest(commands.GetEntitlementsRequest, RequestBase):
    pass


class GetEntitlementCountRequest(commands.GetEntitlementCountRequest, RequestBase):
    pass


class HelloRequest(commands.HelloRequest, RequestBase):
    pass


class GoodbyeRequest(commands.GoodbyeRequest, RequestBase):
    pass


class GetPingSitesRequest(commands.GetPingSitesRequest, RequestBase):
    pass


class GetTelemetryTokenRequest(commands.GetTelemetryTokenRequest, RequestBase):
    pass


class LoginRequest(commands.LoginRequest, RequestBase):
    pass


class GameSpyPreAuthRequest(commands.GameSpyPreAuthRequest, RequestBase):
    pass


class GetPersonasRequest(commands.GetPersonasRequest, RequestBase):
    pass


class LoginPersonaRequest(commands.LoginPersonaRequest, RequestBase):
    pass


class GetAccountRequest(commands.GetAccountRequest, RequestBase):
    pass


class EntitleGameRequest(commands.EntitleGameRequest, RequestBase):
    pass


class EntitleUserRequest(commands.EntitleUserRequest, RequestBase):
    pass
