from typing import Literal

import core.contracts.gateway as gateway

from . import medius_universe_information_server_commands as commands


class RequestBase(gateway.FlatRequest, commands.Command):
    listener: Literal["MUIS", "MUISApi"] = "MUIS"


class ConnectRequest(commands.ConnectRequest, RequestBase):
    pass


class DisconnectRequest(commands.DisconnectRequest, RequestBase):
    pass


class KeepAliveRequest(commands.KeepAliveRequest, RequestBase):
    pass


class AuthorizeRequest(commands.AuthorizeRequest, RequestBase):
    pass


class EchoRequest(commands.EchoRequest, RequestBase):
    pass


class GetUniverseInformationRequest(
    commands.GetUniverseInformationRequest, RequestBase
):
    pass


class GetStatsRequest(commands.GetStatsRequest, RequestBase):
    pass


class UpdateStatsRequest(commands.UpdateStatsRequest, RequestBase):
    pass


class GetAccountRequest(commands.GetAccountRequest, RequestBase):
    pass


class FindAccountRequest(commands.FindAccountRequest, RequestBase):
    pass


class GetLeaderboardRequest(commands.GetLeaderboardRequest, RequestBase):
    pass


class GetClanRequest(commands.GetClanRequest, RequestBase):
    pass


class GetClanMembersRequest(commands.GetClanMembersRequest, RequestBase):
    pass


class AnnouncementsRequest(commands.AnnouncementsRequest, RequestBase):
    pass


class UniverseStatusRequest(commands.UniverseStatusRequest, RequestBase):
    pass


class UnknownResourceRequest(commands.UnknownResourceRequest, RequestBase):
    pass
