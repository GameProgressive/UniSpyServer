from backends.library.abstractions.contracts import DataResponse
from core.contracts.sony_computer_entertainment import (
    medius_universe_information_server_commands as api,
)


class ConnectResponse(DataResponse):
    result: api.ConnectResult


class DisconnectResponse(DataResponse):
    result: api.DisconnectResult


class KeepAliveResponse(DataResponse):
    result: api.KeepAliveResult


class AuthorizeResponse(DataResponse):
    result: api.AuthorizeResult


class EchoResponse(DataResponse):
    result: api.EchoResult


class GetUniverseInformationResponse(DataResponse):
    result: api.GetUniverseInformationResult


class GetStatsResponse(DataResponse):
    result: api.GetStatsResult


class UpdateStatsResponse(DataResponse):
    result: api.UpdateStatsResult


class GetAccountResponse(DataResponse):
    result: api.GetAccountResult


class FindAccountResponse(DataResponse):
    result: api.FindAccountResult


class GetLeaderboardResponse(DataResponse):
    result: api.GetLeaderboardResult


class GetClanResponse(DataResponse):
    result: api.GetClanResult


class GetClanMembersResponse(DataResponse):
    result: api.GetClanMembersResult


class AnnouncementsResponse(DataResponse):
    result: api.AnnouncementsResult


class UniverseStatusResponse(DataResponse):
    result: api.UniverseStatusResult


class UnknownResourceResponse(DataResponse):
    result: api.UnknownResourceResult
