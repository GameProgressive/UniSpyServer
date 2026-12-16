from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class ConnectHandler(CmdHandlerBase):
    request_type = requests.ConnectRequest
    response_type = responses.ConnectResponse
    _result: results.ConnectResult


class DisconnectHandler(CmdHandlerBase):
    request_type = requests.DisconnectRequest
    response_type = responses.DisconnectResponse
    _result: results.DisconnectResult


class KeepAliveHandler(CmdHandlerBase):
    request_type = requests.KeepAliveRequest
    response_type = responses.KeepAliveResponse
    _result: results.KeepAliveResult


class AuthorizeHandler(CmdHandlerBase):
    request_type = requests.AuthorizeRequest
    response_type = responses.AuthorizeResponse
    _result: results.AuthorizeResult


class EchoHandler(CmdHandlerBase):
    request_type = requests.EchoRequest
    response_type = responses.EchoResponse
    _result: results.EchoResult


class GetUniverseInformationHandler(CmdHandlerBase):
    request_type = requests.GetUniverseInformationRequest
    response_type = responses.GetUniverseInformationResponse
    _result: results.GetUniverseInformationResult


class GetStatsHandler(CmdHandlerBase):
    request_type = requests.GetStatsRequest
    response_type = responses.GetStatsResponse
    _result: results.GetStatsResult


class UpdateStatsHandler(CmdHandlerBase):
    request_type = requests.UpdateStatsRequest
    response_type = responses.UpdateStatsResponse
    _result: results.UpdateStatsResult


class GetAccountHandler(CmdHandlerBase):
    request_type = requests.GetAccountRequest
    response_type = responses.GetAccountResponse
    _result: results.GetAccountResult


class FindAccountHandler(CmdHandlerBase):
    request_type = requests.FindAccountRequest
    response_type = responses.FindAccountResponse
    _result: results.FindAccountResult


class GetLeaderboardHandler(CmdHandlerBase):
    request_type = requests.GetLeaderboardRequest
    response_type = responses.GetLeaderboardResponse
    _result: results.GetLeaderboardResult


class GetClanHandler(CmdHandlerBase):
    request_type = requests.GetClanRequest
    response_type = responses.GetClanResponse
    _result: results.GetClanResult


class GetClanMembersHandler(CmdHandlerBase):
    request_type = requests.GetClanMembersRequest
    response_type = responses.GetClanMembersResponse
    _result: results.GetClanMembersResult


class AnnouncementsHandler(CmdHandlerBase):
    request_type = requests.AnnouncementsRequest
    response_type = responses.AnnouncementsResponse
    _result: results.AnnouncementsResult


class UniverseStatusHandler(CmdHandlerBase):
    request_type = requests.UniverseStatusRequest
    response_type = responses.UniverseStatusResponse
    _result: results.UniverseStatusResult


class UnknownResourceHandler(CmdHandlerBase):
    request_type = requests.UnknownResourceRequest
    response_type = responses.UnknownResourceResponse
    _result: results.UnknownResourceResult
