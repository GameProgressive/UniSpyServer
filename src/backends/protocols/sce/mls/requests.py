from typing import Literal

from fastapi import HTTPException

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request
from core.contracts.sce import mls_commands as api


class Packet(Request):
    data: api.Command
    listener: Literal["MLS"] = "MLS"

    def check(self) -> None:
        validate_packet(self.listener, self)
        if self.body or self.data.operation != api.identify(
            self.method, self.path, self.data
        ):
            raise HTTPException(400, "Command does not match request")


class ConnectRequest(Packet):
    data: api.ConnectRequest


class DisconnectRequest(Packet):
    data: api.DisconnectRequest


class KeepAliveRequest(Packet):
    data: api.KeepAliveRequest


class AuthorizeRequest(Packet):
    data: api.AuthorizeRequest


class EchoRequest(Packet):
    data: api.EchoRequest


class EndSessionRequest(Packet):
    data: api.EndSessionRequest


class LogoutRequest(Packet):
    data: api.LogoutRequest


class ChatRequest(Packet):
    data: api.ChatRequest


class ListChannelsRequest(Packet):
    data: api.ListChannelsRequest


class ListChannelsExtraRequest(Packet):
    data: api.ListChannelsExtraRequest


class JoinChannelRequest(Packet):
    data: api.JoinChannelRequest


class ListPlayersRequest(Packet):
    data: api.ListPlayersRequest


class ListPlayersExtraRequest(Packet):
    data: api.ListPlayersExtraRequest


class CreateGameRequest(Packet):
    data: api.CreateGameRequest


class JoinGameRequest(Packet):
    data: api.JoinGameRequest


class ReportGameRequest(Packet):
    data: api.ReportGameRequest


class ListGamesRequest(Packet):
    data: api.ListGamesRequest


class ListGamesExtraRequest(Packet):
    data: api.ListGamesExtraRequest


class CreateClanRequest(Packet):
    data: api.CreateClanRequest


class GetMyClanRequest(Packet):
    data: api.GetMyClanRequest


class GetClanRequest(Packet):
    data: api.GetClanRequest


class GetPlayerRequest(Packet):
    data: api.GetPlayerRequest


class ServerVersionRequest(Packet):
    data: api.ServerVersionRequest


class LocationsRequest(Packet):
    data: api.LocationsRequest


class GetPolicyRequest(Packet):
    data: api.GetPolicyRequest


class FilterTextRequest(Packet):
    data: api.FilterTextRequest


class Directory8E01Request(Packet):
    data: api.Directory8E01Request


class Directory9601Request(Packet):
    data: api.Directory9601Request


class Directory1101Request(Packet):
    data: api.Directory1101Request


class Directory0B04Request(Packet):
    data: api.Directory0B04Request


class Directory5001Request(Packet):
    data: api.Directory5001Request


class Directory4E01Request(Packet):
    data: api.Directory4E01Request


class DirectoryD601Request(Packet):
    data: api.DirectoryD601Request


class Directory0F04Request(Packet):
    data: api.Directory0F04Request


class Directory6401Request(Packet):
    data: api.Directory6401Request


class Directory7A01Request(Packet):
    data: api.Directory7A01Request


class Directory7E01Request(Packet):
    data: api.Directory7E01Request


class Directory4C01Request(Packet):
    data: api.Directory4C01Request


class DirectoryD201Request(Packet):
    data: api.DirectoryD201Request


class Directory0D04Request(Packet):
    data: api.Directory0D04Request


class DirectoryF101Request(Packet):
    data: api.DirectoryF101Request


class Directory1204Request(Packet):
    data: api.Directory1204Request
