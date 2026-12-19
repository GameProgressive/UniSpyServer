from typing import Literal

import core.contracts.gateway as gateway

from . import medius_lobby_server_commands as commands


class RequestBase(gateway.FlatRequest, commands.Command):
    listener: Literal["MLS"] = "MLS"


class ConnectRequest(commands.ConnectRequest, RequestBase):
    pass


class DisconnectRequest(commands.DisconnectRequest, RequestBase):
    pass


class KeepAliveRequest(commands.KeepAliveRequest, RequestBase):
    pass


class AuthorizeRequest(commands.AuthorizeRequest, RequestBase):
    pass


class EchoRequest(commands.EchoRequest, RequestBase):
    pass


class EndSessionRequest(commands.EndSessionRequest, RequestBase):
    pass


class LogoutRequest(commands.LogoutRequest, RequestBase):
    pass


class ChatRequest(commands.ChatRequest, RequestBase):
    pass


class ListChannelsRequest(commands.ListChannelsRequest, RequestBase):
    pass


class ListChannelsExtraRequest(commands.ListChannelsExtraRequest, RequestBase):
    pass


class JoinChannelRequest(commands.JoinChannelRequest, RequestBase):
    pass


class ListPlayersRequest(commands.ListPlayersRequest, RequestBase):
    pass


class ListPlayersExtraRequest(commands.ListPlayersExtraRequest, RequestBase):
    pass


class CreateGameRequest(commands.CreateGameRequest, RequestBase):
    pass


class JoinGameRequest(commands.JoinGameRequest, RequestBase):
    pass


class ReportGameRequest(commands.ReportGameRequest, RequestBase):
    pass


class ListGamesRequest(commands.ListGamesRequest, RequestBase):
    pass


class ListGamesExtraRequest(commands.ListGamesExtraRequest, RequestBase):
    pass


class CreateClanRequest(commands.CreateClanRequest, RequestBase):
    pass


class GetMyClanRequest(commands.GetMyClanRequest, RequestBase):
    pass


class GetClanRequest(commands.GetClanRequest, RequestBase):
    pass


class GetPlayerRequest(commands.GetPlayerRequest, RequestBase):
    pass


class ServerVersionRequest(commands.ServerVersionRequest, RequestBase):
    pass


class LocationsRequest(commands.LocationsRequest, RequestBase):
    pass


class GetPolicyRequest(commands.GetPolicyRequest, RequestBase):
    pass


class FilterTextRequest(commands.FilterTextRequest, RequestBase):
    pass


class Directory8E01Request(commands.Directory8E01Request, RequestBase):
    pass


class Directory9601Request(commands.Directory9601Request, RequestBase):
    pass


class Directory1101Request(commands.Directory1101Request, RequestBase):
    pass


class Directory0B04Request(commands.Directory0B04Request, RequestBase):
    pass


class Directory5001Request(commands.Directory5001Request, RequestBase):
    pass


class Directory4E01Request(commands.Directory4E01Request, RequestBase):
    pass


class DirectoryD601Request(commands.DirectoryD601Request, RequestBase):
    pass


class Directory0F04Request(commands.Directory0F04Request, RequestBase):
    pass


class Directory6401Request(commands.Directory6401Request, RequestBase):
    pass


class Directory7A01Request(commands.Directory7A01Request, RequestBase):
    pass


class Directory7E01Request(commands.Directory7E01Request, RequestBase):
    pass


class Directory4C01Request(commands.Directory4C01Request, RequestBase):
    pass


class DirectoryD201Request(commands.DirectoryD201Request, RequestBase):
    pass


class Directory0D04Request(commands.Directory0D04Request, RequestBase):
    pass


class DirectoryF101Request(commands.DirectoryF101Request, RequestBase):
    pass


class Directory1204Request(commands.Directory1204Request, RequestBase):
    pass
