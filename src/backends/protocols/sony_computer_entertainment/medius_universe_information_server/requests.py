from fastapi import HTTPException

import backends.library.abstractions.contracts as lib
import core.contracts.sony_computer_entertainment.medius_universe_information_server_commands as commands
import core.contracts.sony_computer_entertainment.medius_universe_information_server_requests as fnt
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


class AuthorizeRequest(RequestBase):
    data: fnt.AuthorizeRequest


class EchoRequest(RequestBase):
    data: fnt.EchoRequest


class GetUniverseInformationRequest(RequestBase):
    data: fnt.GetUniverseInformationRequest


class GetStatsRequest(RequestBase):
    data: fnt.GetStatsRequest


class UpdateStatsRequest(RequestBase):
    data: fnt.UpdateStatsRequest


class GetAccountRequest(RequestBase):
    data: fnt.GetAccountRequest


class FindAccountRequest(RequestBase):
    data: fnt.FindAccountRequest


class GetLeaderboardRequest(RequestBase):
    data: fnt.GetLeaderboardRequest


class GetClanRequest(RequestBase):
    data: fnt.GetClanRequest


class GetClanMembersRequest(RequestBase):
    data: fnt.GetClanMembersRequest


class AnnouncementsRequest(RequestBase):
    data: fnt.AnnouncementsRequest


class UniverseStatusRequest(RequestBase):
    data: fnt.UniverseStatusRequest


class UnknownResourceRequest(RequestBase):
    data: fnt.UnknownResourceRequest
