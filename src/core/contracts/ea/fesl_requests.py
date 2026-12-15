from typing import Literal

import core.contracts.ea.fesl_commands as commands
import core.contracts.gateway as gateway


class RequestBase(gateway.Request):
    command: commands.Command
    listener: Literal["FESL", "FESLServer"] = "FESL"


class ConnectRequest(RequestBase):
    command: commands.ConnectRequest


class DisconnectRequest(RequestBase):
    command: commands.DisconnectRequest


class KeepAliveRequest(RequestBase):
    command: commands.KeepAliveRequest


class GetEntitlementsRequest(RequestBase):
    command: commands.GetEntitlementsRequest


class GetEntitlementCountRequest(RequestBase):
    command: commands.GetEntitlementCountRequest


class HelloRequest(RequestBase):
    command: commands.HelloRequest


class GoodbyeRequest(RequestBase):
    command: commands.GoodbyeRequest


class GetPingSitesRequest(RequestBase):
    command: commands.GetPingSitesRequest


class GetTelemetryTokenRequest(RequestBase):
    command: commands.GetTelemetryTokenRequest


class LoginRequest(RequestBase):
    command: commands.LoginRequest


class GameSpyPreAuthRequest(RequestBase):
    command: commands.GameSpyPreAuthRequest


class GetPersonasRequest(RequestBase):
    command: commands.GetPersonasRequest


class LoginPersonaRequest(RequestBase):
    command: commands.LoginPersonaRequest


class GetAccountRequest(RequestBase):
    command: commands.GetAccountRequest


class EntitleGameRequest(RequestBase):
    command: commands.EntitleGameRequest


class EntitleUserRequest(RequestBase):
    command: commands.EntitleUserRequest
