from frontends.library.passwords import derive, lookup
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


class EndSessionHandler(CmdHandlerBase):
    _request: requests.EndSessionRequest
    _response: responses.EndSessionResponse
    _result: results.EndSessionResult


class LogoutHandler(CmdHandlerBase):
    _request: requests.LogoutRequest
    _response: responses.LogoutResponse
    _result: results.LogoutResult


class ChatHandler(CmdHandlerBase):
    _request: requests.ChatRequest
    _response: responses.ChatResponse
    _result: results.ChatResult


class ListChannelsHandler(CmdHandlerBase):
    _request: requests.ListChannelsRequest
    _response: responses.ListChannelsResponse
    _result: results.ListChannelsResult


class ListChannelsExtraHandler(CmdHandlerBase):
    _request: requests.ListChannelsExtraRequest
    _response: responses.ListChannelsExtraResponse
    _result: results.ListChannelsExtraResult


class JoinChannelHandler(CmdHandlerBase):
    _request: requests.JoinChannelRequest
    _response: responses.JoinChannelResponse
    _result: results.JoinChannelResult


class ListPlayersHandler(CmdHandlerBase):
    _request: requests.ListPlayersRequest
    _response: responses.ListPlayersResponse
    _result: results.ListPlayersResult


class ListPlayersExtraHandler(CmdHandlerBase):
    _request: requests.ListPlayersExtraRequest
    _response: responses.ListPlayersExtraResponse
    _result: results.ListPlayersExtraResult


class CreateGameHandler(CmdHandlerBase):
    _request: requests.CreateGameRequest
    _response: responses.CreateGameResponse
    _result: results.CreateGameResult

    def _data_operate(self):
        from base64 import urlsafe_b64decode, urlsafe_b64encode

        item = self.fields["application"]
        if raw := item["game_password"]:
            item["game_password"] = urlsafe_b64encode(
                derive(urlsafe_b64decode(raw), rounds=100000)
            ).decode()
        super()._data_operate()


class JoinGameHandler(CmdHandlerBase):
    _request: requests.JoinGameRequest
    _response: responses.JoinGameResponse
    _result: results.JoinGameResult

    def _data_operate(self):
        from base64 import urlsafe_b64decode, urlsafe_b64encode

        item = self.fields["application"]
        raw, item["game_password"] = item["game_password"], ""
        if raw:
            item["game_password"] = urlsafe_b64encode(
                derive(urlsafe_b64decode(raw), lookup(self), rounds=100000)
            ).decode()
        super()._data_operate()


class ReportGameHandler(CmdHandlerBase):
    _request: requests.ReportGameRequest
    _response: responses.ReportGameResponse
    _result: results.ReportGameResult


class ListGamesHandler(CmdHandlerBase):
    _request: requests.ListGamesRequest
    _response: responses.ListGamesResponse
    _result: results.ListGamesResult


class ListGamesExtraHandler(CmdHandlerBase):
    _request: requests.ListGamesExtraRequest
    _response: responses.ListGamesExtraResponse
    _result: results.ListGamesExtraResult


class CreateClanHandler(CmdHandlerBase):
    _request: requests.CreateClanRequest
    _response: responses.CreateClanResponse
    _result: results.CreateClanResult


class GetMyClanHandler(CmdHandlerBase):
    _request: requests.GetMyClanRequest
    _response: responses.GetMyClanResponse
    _result: results.GetMyClanResult


class GetClanHandler(CmdHandlerBase):
    _request: requests.GetClanRequest
    _response: responses.GetClanResponse
    _result: results.GetClanResult


class GetPlayerHandler(CmdHandlerBase):
    _request: requests.GetPlayerRequest
    _response: responses.GetPlayerResponse
    _result: results.GetPlayerResult


class ServerVersionHandler(CmdHandlerBase):
    _request: requests.ServerVersionRequest
    _response: responses.ServerVersionResponse
    _result: results.ServerVersionResult


class LocationsHandler(CmdHandlerBase):
    _request: requests.LocationsRequest
    _response: responses.LocationsResponse
    _result: results.LocationsResult


class GetPolicyHandler(CmdHandlerBase):
    _request: requests.GetPolicyRequest
    _response: responses.GetPolicyResponse
    _result: results.GetPolicyResult


class FilterTextHandler(CmdHandlerBase):
    _request: requests.FilterTextRequest
    _response: responses.FilterTextResponse
    _result: results.FilterTextResult


class Directory8E01Handler(CmdHandlerBase):
    _request: requests.Directory8E01Request
    _response: responses.Directory8E01Response
    _result: results.Directory8E01Result


class Directory9601Handler(CmdHandlerBase):
    _request: requests.Directory9601Request
    _response: responses.Directory9601Response
    _result: results.Directory9601Result


class Directory1101Handler(CmdHandlerBase):
    _request: requests.Directory1101Request
    _response: responses.Directory1101Response
    _result: results.Directory1101Result


class Directory0B04Handler(CmdHandlerBase):
    _request: requests.Directory0B04Request
    _response: responses.Directory0B04Response
    _result: results.Directory0B04Result


class Directory5001Handler(CmdHandlerBase):
    _request: requests.Directory5001Request
    _response: responses.Directory5001Response
    _result: results.Directory5001Result


class Directory4E01Handler(CmdHandlerBase):
    _request: requests.Directory4E01Request
    _response: responses.Directory4E01Response
    _result: results.Directory4E01Result


class DirectoryD601Handler(CmdHandlerBase):
    _request: requests.DirectoryD601Request
    _response: responses.DirectoryD601Response
    _result: results.DirectoryD601Result


class Directory0F04Handler(CmdHandlerBase):
    _request: requests.Directory0F04Request
    _response: responses.Directory0F04Response
    _result: results.Directory0F04Result


class Directory6401Handler(CmdHandlerBase):
    _request: requests.Directory6401Request
    _response: responses.Directory6401Response
    _result: results.Directory6401Result


class Directory7A01Handler(CmdHandlerBase):
    _request: requests.Directory7A01Request
    _response: responses.Directory7A01Response
    _result: results.Directory7A01Result


class Directory7E01Handler(CmdHandlerBase):
    _request: requests.Directory7E01Request
    _response: responses.Directory7E01Response
    _result: results.Directory7E01Result


class Directory4C01Handler(CmdHandlerBase):
    _request: requests.Directory4C01Request
    _response: responses.Directory4C01Response
    _result: results.Directory4C01Result


class DirectoryD201Handler(CmdHandlerBase):
    _request: requests.DirectoryD201Request
    _response: responses.DirectoryD201Response
    _result: results.DirectoryD201Result


class Directory0D04Handler(CmdHandlerBase):
    _request: requests.Directory0D04Request
    _response: responses.Directory0D04Response
    _result: results.Directory0D04Result


class DirectoryF101Handler(CmdHandlerBase):
    _request: requests.DirectoryF101Request
    _response: responses.DirectoryF101Response
    _result: results.DirectoryF101Result


class Directory1204Handler(CmdHandlerBase):
    _request: requests.Directory1204Request
    _response: responses.Directory1204Response
    _result: results.Directory1204Result
