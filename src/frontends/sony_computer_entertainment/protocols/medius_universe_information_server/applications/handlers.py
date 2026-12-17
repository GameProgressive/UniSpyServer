from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class ConnectHandler(CmdHandlerBase):
    _request: requests.ConnectRequest
    _response: responses.ConnectResponse
    _result: results.ConnectResult


class DisconnectHandler(CmdHandlerBase):
    _request: requests.DisconnectRequest
    _response: responses.DisconnectResponse
    _result: results.DisconnectResult


class KeepAliveHandler(CmdHandlerBase):
    _request: requests.KeepAliveRequest
    _response: responses.KeepAliveResponse
    _result: results.KeepAliveResult


class AuthorizeHandler(CmdHandlerBase):
    _request: requests.AuthorizeRequest
    _response: responses.AuthorizeResponse
    _result: results.AuthorizeResult


class EchoHandler(CmdHandlerBase):
    _request: requests.EchoRequest
    _response: responses.EchoResponse
    _result: results.EchoResult


class GetUniverseInformationHandler(CmdHandlerBase):
    _request: requests.GetUniverseInformationRequest
    _response: responses.GetUniverseInformationResponse
    _result: results.GetUniverseInformationResult


class GetStatsHandler(CmdHandlerBase):
    _request: requests.GetStatsRequest
    _response: responses.GetStatsResponse
    _result: results.GetStatsResult


class UpdateStatsHandler(CmdHandlerBase):
    _request: requests.UpdateStatsRequest
    _response: responses.UpdateStatsResponse
    _result: results.UpdateStatsResult


class GetAccountHandler(CmdHandlerBase):
    _request: requests.GetAccountRequest
    _response: responses.GetAccountResponse
    _result: results.GetAccountResult


class FindAccountHandler(CmdHandlerBase):
    _request: requests.FindAccountRequest
    _response: responses.FindAccountResponse
    _result: results.FindAccountResult


class GetLeaderboardHandler(CmdHandlerBase):
    _request: requests.GetLeaderboardRequest
    _response: responses.GetLeaderboardResponse
    _result: results.GetLeaderboardResult


class GetClanHandler(CmdHandlerBase):
    _request: requests.GetClanRequest
    _response: responses.GetClanResponse
    _result: results.GetClanResult


class GetClanMembersHandler(CmdHandlerBase):
    _request: requests.GetClanMembersRequest
    _response: responses.GetClanMembersResponse
    _result: results.GetClanMembersResult


class AnnouncementsHandler(CmdHandlerBase):
    _request: requests.AnnouncementsRequest
    _response: responses.AnnouncementsResponse
    _result: results.AnnouncementsResult


class UniverseStatusHandler(CmdHandlerBase):
    _request: requests.UniverseStatusRequest
    _response: responses.UniverseStatusResponse
    _result: results.UniverseStatusResult


class UnknownResourceHandler(CmdHandlerBase):
    _request: requests.UnknownResourceRequest
    _response: responses.UnknownResourceResponse
    _result: results.UnknownResourceResult
