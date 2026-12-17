from fastapi import HTTPException

import backends.library.abstractions.contracts as lib
import core.contracts.electronic_arts.fesl_commands as commands
import core.contracts.electronic_arts.fesl_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.RequestBase

    def check(self) -> None:
        packet = self.data
        validate_packet(packet.listener, packet)
        if packet.body or packet.command.operation != commands.identify(
            packet.method, packet.path, packet.command
        ):
            raise HTTPException(400, "Command does not match request")


class ConnectRequest(RequestBase):
    data: fnt.ConnectRequest


class DisconnectRequest(RequestBase):
    data: fnt.DisconnectRequest


class KeepAliveRequest(RequestBase):
    data: fnt.KeepAliveRequest


class GetEntitlementsRequest(RequestBase):
    data: fnt.GetEntitlementsRequest


class GetEntitlementCountRequest(RequestBase):
    data: fnt.GetEntitlementCountRequest


class HelloRequest(RequestBase):
    data: fnt.HelloRequest


class GoodbyeRequest(RequestBase):
    data: fnt.GoodbyeRequest


class GetPingSitesRequest(RequestBase):
    data: fnt.GetPingSitesRequest


class GetTelemetryTokenRequest(RequestBase):
    data: fnt.GetTelemetryTokenRequest


class LoginRequest(RequestBase):
    data: fnt.LoginRequest


class GameSpyPreAuthRequest(RequestBase):
    data: fnt.GameSpyPreAuthRequest


class GetPersonasRequest(RequestBase):
    data: fnt.GetPersonasRequest


class LoginPersonaRequest(RequestBase):
    data: fnt.LoginPersonaRequest


class GetAccountRequest(RequestBase):
    data: fnt.GetAccountRequest


class EntitleGameRequest(RequestBase):
    data: fnt.EntitleGameRequest


class EntitleUserRequest(RequestBase):
    data: fnt.EntitleUserRequest
