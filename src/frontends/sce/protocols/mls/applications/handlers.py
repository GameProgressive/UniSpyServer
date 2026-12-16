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


class EndSessionHandler(CmdHandlerBase):
    request_type = requests.EndSessionRequest
    response_type = responses.EndSessionResponse
    _result: results.EndSessionResult


class LogoutHandler(CmdHandlerBase):
    request_type = requests.LogoutRequest
    response_type = responses.LogoutResponse
    _result: results.LogoutResult


class ChatHandler(CmdHandlerBase):
    request_type = requests.ChatRequest
    response_type = responses.ChatResponse
    _result: results.ChatResult


class ListChannelsHandler(CmdHandlerBase):
    request_type = requests.ListChannelsRequest
    response_type = responses.ListChannelsResponse
    _result: results.ListChannelsResult


class ListChannelsExtraHandler(CmdHandlerBase):
    request_type = requests.ListChannelsExtraRequest
    response_type = responses.ListChannelsExtraResponse
    _result: results.ListChannelsExtraResult


class JoinChannelHandler(CmdHandlerBase):
    request_type = requests.JoinChannelRequest
    response_type = responses.JoinChannelResponse
    _result: results.JoinChannelResult


class ListPlayersHandler(CmdHandlerBase):
    request_type = requests.ListPlayersRequest
    response_type = responses.ListPlayersResponse
    _result: results.ListPlayersResult


class ListPlayersExtraHandler(CmdHandlerBase):
    request_type = requests.ListPlayersExtraRequest
    response_type = responses.ListPlayersExtraResponse
    _result: results.ListPlayersExtraResult


class CreateGameHandler(CmdHandlerBase):
    request_type = requests.CreateGameRequest
    response_type = responses.CreateGameResponse
    _result: results.CreateGameResult


class JoinGameHandler(CmdHandlerBase):
    request_type = requests.JoinGameRequest
    response_type = responses.JoinGameResponse
    _result: results.JoinGameResult


class ReportGameHandler(CmdHandlerBase):
    request_type = requests.ReportGameRequest
    response_type = responses.ReportGameResponse
    _result: results.ReportGameResult


class ListGamesHandler(CmdHandlerBase):
    request_type = requests.ListGamesRequest
    response_type = responses.ListGamesResponse
    _result: results.ListGamesResult


class ListGamesExtraHandler(CmdHandlerBase):
    request_type = requests.ListGamesExtraRequest
    response_type = responses.ListGamesExtraResponse
    _result: results.ListGamesExtraResult


class CreateClanHandler(CmdHandlerBase):
    request_type = requests.CreateClanRequest
    response_type = responses.CreateClanResponse
    _result: results.CreateClanResult


class GetMyClanHandler(CmdHandlerBase):
    request_type = requests.GetMyClanRequest
    response_type = responses.GetMyClanResponse
    _result: results.GetMyClanResult


class GetClanHandler(CmdHandlerBase):
    request_type = requests.GetClanRequest
    response_type = responses.GetClanResponse
    _result: results.GetClanResult


class GetPlayerHandler(CmdHandlerBase):
    request_type = requests.GetPlayerRequest
    response_type = responses.GetPlayerResponse
    _result: results.GetPlayerResult


class ServerVersionHandler(CmdHandlerBase):
    request_type = requests.ServerVersionRequest
    response_type = responses.ServerVersionResponse
    _result: results.ServerVersionResult


class LocationsHandler(CmdHandlerBase):
    request_type = requests.LocationsRequest
    response_type = responses.LocationsResponse
    _result: results.LocationsResult


class GetPolicyHandler(CmdHandlerBase):
    request_type = requests.GetPolicyRequest
    response_type = responses.GetPolicyResponse
    _result: results.GetPolicyResult


class FilterTextHandler(CmdHandlerBase):
    request_type = requests.FilterTextRequest
    response_type = responses.FilterTextResponse
    _result: results.FilterTextResult


class Directory8E01Handler(CmdHandlerBase):
    request_type = requests.Directory8E01Request
    response_type = responses.Directory8E01Response
    _result: results.Directory8E01Result


class Directory9601Handler(CmdHandlerBase):
    request_type = requests.Directory9601Request
    response_type = responses.Directory9601Response
    _result: results.Directory9601Result


class Directory1101Handler(CmdHandlerBase):
    request_type = requests.Directory1101Request
    response_type = responses.Directory1101Response
    _result: results.Directory1101Result


class Directory0B04Handler(CmdHandlerBase):
    request_type = requests.Directory0B04Request
    response_type = responses.Directory0B04Response
    _result: results.Directory0B04Result


class Directory5001Handler(CmdHandlerBase):
    request_type = requests.Directory5001Request
    response_type = responses.Directory5001Response
    _result: results.Directory5001Result


class Directory4E01Handler(CmdHandlerBase):
    request_type = requests.Directory4E01Request
    response_type = responses.Directory4E01Response
    _result: results.Directory4E01Result


class DirectoryD601Handler(CmdHandlerBase):
    request_type = requests.DirectoryD601Request
    response_type = responses.DirectoryD601Response
    _result: results.DirectoryD601Result


class Directory0F04Handler(CmdHandlerBase):
    request_type = requests.Directory0F04Request
    response_type = responses.Directory0F04Response
    _result: results.Directory0F04Result


class Directory6401Handler(CmdHandlerBase):
    request_type = requests.Directory6401Request
    response_type = responses.Directory6401Response
    _result: results.Directory6401Result


class Directory7A01Handler(CmdHandlerBase):
    request_type = requests.Directory7A01Request
    response_type = responses.Directory7A01Response
    _result: results.Directory7A01Result


class Directory7E01Handler(CmdHandlerBase):
    request_type = requests.Directory7E01Request
    response_type = responses.Directory7E01Response
    _result: results.Directory7E01Result


class Directory4C01Handler(CmdHandlerBase):
    request_type = requests.Directory4C01Request
    response_type = responses.Directory4C01Response
    _result: results.Directory4C01Result


class DirectoryD201Handler(CmdHandlerBase):
    request_type = requests.DirectoryD201Request
    response_type = responses.DirectoryD201Response
    _result: results.DirectoryD201Result


class Directory0D04Handler(CmdHandlerBase):
    request_type = requests.Directory0D04Request
    response_type = responses.Directory0D04Response
    _result: results.Directory0D04Result


class DirectoryF101Handler(CmdHandlerBase):
    request_type = requests.DirectoryF101Request
    response_type = responses.DirectoryF101Response
    _result: results.DirectoryF101Result


class Directory1204Handler(CmdHandlerBase):
    request_type = requests.Directory1204Request
    response_type = responses.Directory1204Response
    _result: results.Directory1204Result
