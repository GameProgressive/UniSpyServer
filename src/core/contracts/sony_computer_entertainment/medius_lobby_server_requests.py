from typing import Literal

import core.contracts.gateway as gateway

from . import medius_lobby_server_commands as commands


class RequestBase(gateway.Request):
    command: commands.Command
    listener: Literal["MLS"] = "MLS"


class ConnectRequest(RequestBase):
    command: commands.ConnectRequest


class DisconnectRequest(RequestBase):
    command: commands.DisconnectRequest


class KeepAliveRequest(RequestBase):
    command: commands.KeepAliveRequest


class AuthorizeRequest(RequestBase):
    command: commands.AuthorizeRequest


class EchoRequest(RequestBase):
    command: commands.EchoRequest


class EndSessionRequest(RequestBase):
    command: commands.EndSessionRequest


class LogoutRequest(RequestBase):
    command: commands.LogoutRequest


class ChatRequest(RequestBase):
    command: commands.ChatRequest


class ListChannelsRequest(RequestBase):
    command: commands.ListChannelsRequest


class ListChannelsExtraRequest(RequestBase):
    command: commands.ListChannelsExtraRequest


class JoinChannelRequest(RequestBase):
    command: commands.JoinChannelRequest


class ListPlayersRequest(RequestBase):
    command: commands.ListPlayersRequest


class ListPlayersExtraRequest(RequestBase):
    command: commands.ListPlayersExtraRequest


class CreateGameRequest(RequestBase):
    command: commands.CreateGameRequest


class JoinGameRequest(RequestBase):
    command: commands.JoinGameRequest


class ReportGameRequest(RequestBase):
    command: commands.ReportGameRequest


class ListGamesRequest(RequestBase):
    command: commands.ListGamesRequest


class ListGamesExtraRequest(RequestBase):
    command: commands.ListGamesExtraRequest


class CreateClanRequest(RequestBase):
    command: commands.CreateClanRequest


class GetMyClanRequest(RequestBase):
    command: commands.GetMyClanRequest


class GetClanRequest(RequestBase):
    command: commands.GetClanRequest


class GetPlayerRequest(RequestBase):
    command: commands.GetPlayerRequest


class ServerVersionRequest(RequestBase):
    command: commands.ServerVersionRequest


class LocationsRequest(RequestBase):
    command: commands.LocationsRequest


class GetPolicyRequest(RequestBase):
    command: commands.GetPolicyRequest


class FilterTextRequest(RequestBase):
    command: commands.FilterTextRequest


class Directory8E01Request(RequestBase):
    command: commands.Directory8E01Request


class Directory9601Request(RequestBase):
    command: commands.Directory9601Request


class Directory1101Request(RequestBase):
    command: commands.Directory1101Request


class Directory0B04Request(RequestBase):
    command: commands.Directory0B04Request


class Directory5001Request(RequestBase):
    command: commands.Directory5001Request


class Directory4E01Request(RequestBase):
    command: commands.Directory4E01Request


class DirectoryD601Request(RequestBase):
    command: commands.DirectoryD601Request


class Directory0F04Request(RequestBase):
    command: commands.Directory0F04Request


class Directory6401Request(RequestBase):
    command: commands.Directory6401Request


class Directory7A01Request(RequestBase):
    command: commands.Directory7A01Request


class Directory7E01Request(RequestBase):
    command: commands.Directory7E01Request


class Directory4C01Request(RequestBase):
    command: commands.Directory4C01Request


class DirectoryD201Request(RequestBase):
    command: commands.DirectoryD201Request


class Directory0D04Request(RequestBase):
    command: commands.Directory0D04Request


class DirectoryF101Request(RequestBase):
    command: commands.DirectoryF101Request


class Directory1204Request(RequestBase):
    command: commands.Directory1204Request
