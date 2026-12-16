import core.contracts.sce.muis_commands as fnt

from ..abstractions.contracts import RequestBase


class ConnectRequest(RequestBase):
    model = fnt.ConnectRequest


class DisconnectRequest(RequestBase):
    model = fnt.DisconnectRequest


class KeepAliveRequest(RequestBase):
    model = fnt.KeepAliveRequest


class AuthorizeRequest(RequestBase):
    model = fnt.AuthorizeRequest


class EchoRequest(RequestBase):
    model = fnt.EchoRequest


class GetUniverseInformationRequest(RequestBase):
    model = fnt.GetUniverseInformationRequest


class GetStatsRequest(RequestBase):
    model = fnt.GetStatsRequest


class UpdateStatsRequest(RequestBase):
    model = fnt.UpdateStatsRequest


class GetAccountRequest(RequestBase):
    model = fnt.GetAccountRequest


class FindAccountRequest(RequestBase):
    model = fnt.FindAccountRequest


class GetLeaderboardRequest(RequestBase):
    model = fnt.GetLeaderboardRequest


class GetClanRequest(RequestBase):
    model = fnt.GetClanRequest


class GetClanMembersRequest(RequestBase):
    model = fnt.GetClanMembersRequest


class AnnouncementsRequest(RequestBase):
    model = fnt.AnnouncementsRequest


class UniverseStatusRequest(RequestBase):
    model = fnt.UniverseStatusRequest


class UnknownResourceRequest(RequestBase):
    model = fnt.UnknownResourceRequest
