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


class EndSessionResponse(ResponseBase):
    model = results.EndSessionResult


class LogoutResponse(ResponseBase):
    model = results.LogoutResult


class ChatResponse(ResponseBase):
    model = results.ChatResult


class ListChannelsResponse(ResponseBase):
    model = results.ListChannelsResult


class ListChannelsExtraResponse(ResponseBase):
    model = results.ListChannelsExtraResult


class JoinChannelResponse(ResponseBase):
    model = results.JoinChannelResult


class ListPlayersResponse(ResponseBase):
    model = results.ListPlayersResult


class ListPlayersExtraResponse(ResponseBase):
    model = results.ListPlayersExtraResult


class CreateGameResponse(ResponseBase):
    model = results.CreateGameResult


class JoinGameResponse(ResponseBase):
    model = results.JoinGameResult


class ReportGameResponse(ResponseBase):
    model = results.ReportGameResult


class ListGamesResponse(ResponseBase):
    model = results.ListGamesResult


class ListGamesExtraResponse(ResponseBase):
    model = results.ListGamesExtraResult


class CreateClanResponse(ResponseBase):
    model = results.CreateClanResult


class GetMyClanResponse(ResponseBase):
    model = results.GetMyClanResult


class GetClanResponse(ResponseBase):
    model = results.GetClanResult


class GetPlayerResponse(ResponseBase):
    model = results.GetPlayerResult


class ServerVersionResponse(ResponseBase):
    model = results.ServerVersionResult


class LocationsResponse(ResponseBase):
    model = results.LocationsResult


class GetPolicyResponse(ResponseBase):
    model = results.GetPolicyResult


class FilterTextResponse(ResponseBase):
    model = results.FilterTextResult


class Directory8E01Response(ResponseBase):
    model = results.Directory8E01Result


class Directory9601Response(ResponseBase):
    model = results.Directory9601Result


class Directory1101Response(ResponseBase):
    model = results.Directory1101Result


class Directory0B04Response(ResponseBase):
    model = results.Directory0B04Result


class Directory5001Response(ResponseBase):
    model = results.Directory5001Result


class Directory4E01Response(ResponseBase):
    model = results.Directory4E01Result


class DirectoryD601Response(ResponseBase):
    model = results.DirectoryD601Result


class Directory0F04Response(ResponseBase):
    model = results.Directory0F04Result


class Directory6401Response(ResponseBase):
    model = results.Directory6401Result


class Directory7A01Response(ResponseBase):
    model = results.Directory7A01Result


class Directory7E01Response(ResponseBase):
    model = results.Directory7E01Result


class Directory4C01Response(ResponseBase):
    model = results.Directory4C01Result


class DirectoryD201Response(ResponseBase):
    model = results.DirectoryD201Result


class Directory0D04Response(ResponseBase):
    model = results.Directory0D04Result


class DirectoryF101Response(ResponseBase):
    model = results.DirectoryF101Result


class Directory1204Response(ResponseBase):
    model = results.Directory1204Result
