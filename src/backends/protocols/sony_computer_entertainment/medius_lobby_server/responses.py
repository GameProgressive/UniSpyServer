from backends.library.abstractions.contracts import DataResponse
from core.contracts.sony_computer_entertainment import (
    medius_lobby_server_commands as api,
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


class EndSessionResponse(DataResponse):
    result: api.EndSessionResult


class LogoutResponse(DataResponse):
    result: api.LogoutResult


class ChatResponse(DataResponse):
    result: api.ChatResult


class ListChannelsResponse(DataResponse):
    result: api.ListChannelsResult


class ListChannelsExtraResponse(DataResponse):
    result: api.ListChannelsExtraResult


class JoinChannelResponse(DataResponse):
    result: api.JoinChannelResult


class ListPlayersResponse(DataResponse):
    result: api.ListPlayersResult


class ListPlayersExtraResponse(DataResponse):
    result: api.ListPlayersExtraResult


class CreateGameResponse(DataResponse):
    result: api.CreateGameResult


class JoinGameResponse(DataResponse):
    result: api.JoinGameResult


class ReportGameResponse(DataResponse):
    result: api.ReportGameResult


class ListGamesResponse(DataResponse):
    result: api.ListGamesResult


class ListGamesExtraResponse(DataResponse):
    result: api.ListGamesExtraResult


class CreateClanResponse(DataResponse):
    result: api.CreateClanResult


class GetMyClanResponse(DataResponse):
    result: api.GetMyClanResult


class GetClanResponse(DataResponse):
    result: api.GetClanResult


class GetPlayerResponse(DataResponse):
    result: api.GetPlayerResult


class ServerVersionResponse(DataResponse):
    result: api.ServerVersionResult


class LocationsResponse(DataResponse):
    result: api.LocationsResult


class GetPolicyResponse(DataResponse):
    result: api.GetPolicyResult


class FilterTextResponse(DataResponse):
    result: api.FilterTextResult


class Directory8E01Response(DataResponse):
    result: api.Directory8E01Result


class Directory9601Response(DataResponse):
    result: api.Directory9601Result


class Directory1101Response(DataResponse):
    result: api.Directory1101Result


class Directory0B04Response(DataResponse):
    result: api.Directory0B04Result


class Directory5001Response(DataResponse):
    result: api.Directory5001Result


class Directory4E01Response(DataResponse):
    result: api.Directory4E01Result


class DirectoryD601Response(DataResponse):
    result: api.DirectoryD601Result


class Directory0F04Response(DataResponse):
    result: api.Directory0F04Result


class Directory6401Response(DataResponse):
    result: api.Directory6401Result


class Directory7A01Response(DataResponse):
    result: api.Directory7A01Result


class Directory7E01Response(DataResponse):
    result: api.Directory7E01Result


class Directory4C01Response(DataResponse):
    result: api.Directory4C01Result


class DirectoryD201Response(DataResponse):
    result: api.DirectoryD201Result


class Directory0D04Response(DataResponse):
    result: api.Directory0D04Result


class DirectoryF101Response(DataResponse):
    result: api.DirectoryF101Result


class Directory1204Response(DataResponse):
    result: api.Directory1204Result
