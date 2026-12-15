from typing import Literal

from fastapi import HTTPException

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request
from core.contracts.sce import muis_commands as api


class Packet(Request):
    data: api.Command
    listener: Literal["MUIS", "MUISApi"] = "MUIS"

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


class AuthorizeRequest(Packet):
    data: api.AuthorizeRequest


class EchoRequest(Packet):
    data: api.EchoRequest


class GetUniverseInformationRequest(Packet):
    data: api.GetUniverseInformationRequest


class GetStatsRequest(Packet):
    data: api.GetStatsRequest


class UpdateStatsRequest(Packet):
    data: api.UpdateStatsRequest


class GetAccountRequest(Packet):
    data: api.GetAccountRequest


class FindAccountRequest(Packet):
    data: api.FindAccountRequest


class GetLeaderboardRequest(Packet):
    data: api.GetLeaderboardRequest


class GetClanRequest(Packet):
    data: api.GetClanRequest


class GetClanMembersRequest(Packet):
    data: api.GetClanMembersRequest


class AnnouncementsRequest(Packet):
    data: api.AnnouncementsRequest


class UniverseStatusRequest(Packet):
    data: api.UniverseStatusRequest


class UnknownResourceRequest(Packet):
    data: api.UnknownResourceRequest
