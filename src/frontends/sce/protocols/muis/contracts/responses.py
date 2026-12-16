from ..abstractions.contracts import ResponseBase
from . import results


class ConnectResponse(ResponseBase):
    model = results.ConnectResult


class DisconnectResponse(ResponseBase):
    model = results.DisconnectResult


class KeepAliveResponse(ResponseBase):
    model = results.KeepAliveResult


class AuthorizeResponse(ResponseBase):
    model = results.AuthorizeResult


class EchoResponse(ResponseBase):
    model = results.EchoResult


class GetUniverseInformationResponse(ResponseBase):
    model = results.GetUniverseInformationResult


class GetStatsResponse(ResponseBase):
    model = results.GetStatsResult


class UpdateStatsResponse(ResponseBase):
    model = results.UpdateStatsResult


class GetAccountResponse(ResponseBase):
    model = results.GetAccountResult


class FindAccountResponse(ResponseBase):
    model = results.FindAccountResult


class GetLeaderboardResponse(ResponseBase):
    model = results.GetLeaderboardResult


class GetClanResponse(ResponseBase):
    model = results.GetClanResult


class GetClanMembersResponse(ResponseBase):
    model = results.GetClanMembersResult


class AnnouncementsResponse(ResponseBase):
    model = results.AnnouncementsResult


class UniverseStatusResponse(ResponseBase):
    model = results.UniverseStatusResult


class UnknownResourceResponse(ResponseBase):
    model = results.UnknownResourceResult
