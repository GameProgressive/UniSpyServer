import core.contracts.sce.mls_commands as fnt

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


class EndSessionRequest(RequestBase):
    model = fnt.EndSessionRequest


class LogoutRequest(RequestBase):
    model = fnt.LogoutRequest


class ChatRequest(RequestBase):
    model = fnt.ChatRequest


class ListChannelsRequest(RequestBase):
    model = fnt.ListChannelsRequest


class ListChannelsExtraRequest(RequestBase):
    model = fnt.ListChannelsExtraRequest


class JoinChannelRequest(RequestBase):
    model = fnt.JoinChannelRequest


class ListPlayersRequest(RequestBase):
    model = fnt.ListPlayersRequest


class ListPlayersExtraRequest(RequestBase):
    model = fnt.ListPlayersExtraRequest


class CreateGameRequest(RequestBase):
    model = fnt.CreateGameRequest


class JoinGameRequest(RequestBase):
    model = fnt.JoinGameRequest


class ReportGameRequest(RequestBase):
    model = fnt.ReportGameRequest


class ListGamesRequest(RequestBase):
    model = fnt.ListGamesRequest


class ListGamesExtraRequest(RequestBase):
    model = fnt.ListGamesExtraRequest


class CreateClanRequest(RequestBase):
    model = fnt.CreateClanRequest


class GetMyClanRequest(RequestBase):
    model = fnt.GetMyClanRequest


class GetClanRequest(RequestBase):
    model = fnt.GetClanRequest


class GetPlayerRequest(RequestBase):
    model = fnt.GetPlayerRequest


class ServerVersionRequest(RequestBase):
    model = fnt.ServerVersionRequest


class LocationsRequest(RequestBase):
    model = fnt.LocationsRequest


class GetPolicyRequest(RequestBase):
    model = fnt.GetPolicyRequest


class FilterTextRequest(RequestBase):
    model = fnt.FilterTextRequest


class Directory8E01Request(RequestBase):
    model = fnt.Directory8E01Request


class Directory9601Request(RequestBase):
    model = fnt.Directory9601Request


class Directory1101Request(RequestBase):
    model = fnt.Directory1101Request


class Directory0B04Request(RequestBase):
    model = fnt.Directory0B04Request


class Directory5001Request(RequestBase):
    model = fnt.Directory5001Request


class Directory4E01Request(RequestBase):
    model = fnt.Directory4E01Request


class DirectoryD601Request(RequestBase):
    model = fnt.DirectoryD601Request


class Directory0F04Request(RequestBase):
    model = fnt.Directory0F04Request


class Directory6401Request(RequestBase):
    model = fnt.Directory6401Request


class Directory7A01Request(RequestBase):
    model = fnt.Directory7A01Request


class Directory7E01Request(RequestBase):
    model = fnt.Directory7E01Request


class Directory4C01Request(RequestBase):
    model = fnt.Directory4C01Request


class DirectoryD201Request(RequestBase):
    model = fnt.DirectoryD201Request


class Directory0D04Request(RequestBase):
    model = fnt.Directory0D04Request


class DirectoryF101Request(RequestBase):
    model = fnt.DirectoryF101Request


class Directory1204Request(RequestBase):
    model = fnt.Directory1204Request
