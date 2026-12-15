from typing import Literal

from fastapi import HTTPException

from backends.library.abstractions.rpc import validate_packet
from core.contracts.ea import fesl_commands as api
from core.contracts.gateway import Request


class Packet(Request):
    data: api.Command
    listener: Literal["FESL", "FESLServer"] = "FESL"

    def check(self) -> None:
        validate_packet(self.listener, self)
        if self.body or self.data.operation != api.identify(
            self.method, self.path, self.data
        ):
            raise HTTPException(400, "Command does not match request")


class ConnectRequest(Packet):
    data: api.ConnectRequest


class DisconnectRequest(Packet):
    data: api.DisconnectRequest


class KeepAliveRequest(Packet):
    data: api.KeepAliveRequest


class GetEntitlementsRequest(Packet):
    data: api.GetEntitlementsRequest


class GetEntitlementCountRequest(Packet):
    data: api.GetEntitlementCountRequest


class HelloRequest(Packet):
    data: api.HelloRequest


class GoodbyeRequest(Packet):
    data: api.GoodbyeRequest


class GetPingSitesRequest(Packet):
    data: api.GetPingSitesRequest


class GetTelemetryTokenRequest(Packet):
    data: api.GetTelemetryTokenRequest


class LoginRequest(Packet):
    data: api.LoginRequest


class GameSpyPreAuthRequest(Packet):
    data: api.GameSpyPreAuthRequest


class GetPersonasRequest(Packet):
    data: api.GetPersonasRequest


class LoginPersonaRequest(Packet):
    data: api.LoginPersonaRequest


class GetAccountRequest(Packet):
    data: api.GetAccountRequest


class EntitleGameRequest(Packet):
    data: api.EntitleGameRequest


class EntitleUserRequest(Packet):
    data: api.EntitleUserRequest
