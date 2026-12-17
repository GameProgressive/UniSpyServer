from typing import Literal

import core.contracts.gateway as gateway

from . import medius_universe_information_server_commands as commands


class RequestBase(gateway.Request):
    command: commands.Command
    listener: Literal["MUIS", "MUISApi"] = "MUIS"


class ConnectRequest(RequestBase):
    command: commands.ConnectRequest


class DisconnectRequest(RequestBase):
    command: commands.DisconnectRequest


class KeepAliveRequest(RequestBase):
    command: commands.KeepAliveRequest


class AuthorizeRequest(RequestBase):
    command: commands.AuthorizeRequest


class EchoRequest(RequestBase):
    command: commands.EchoRequest


class GetUniverseInformationRequest(RequestBase):
    command: commands.GetUniverseInformationRequest


class GetStatsRequest(RequestBase):
    command: commands.GetStatsRequest


class UpdateStatsRequest(RequestBase):
    command: commands.UpdateStatsRequest


class GetAccountRequest(RequestBase):
    command: commands.GetAccountRequest


class FindAccountRequest(RequestBase):
    command: commands.FindAccountRequest


class GetLeaderboardRequest(RequestBase):
    command: commands.GetLeaderboardRequest


class GetClanRequest(RequestBase):
    command: commands.GetClanRequest


class GetClanMembersRequest(RequestBase):
    command: commands.GetClanMembersRequest


class AnnouncementsRequest(RequestBase):
    command: commands.AnnouncementsRequest


class UniverseStatusRequest(RequestBase):
    command: commands.UniverseStatusRequest


class UnknownResourceRequest(RequestBase):
    command: commands.UnknownResourceRequest
