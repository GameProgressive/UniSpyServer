from fastapi import HTTPException

import backends.library.abstractions.contracts as lib
import core.contracts.sony_computer_entertainment.medius_lobby_server_commands as commands
import core.contracts.sony_computer_entertainment.medius_lobby_server_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.RequestBase

    def check(self) -> None:
        packet = self.data
        validate_packet(packet.listener, packet)
        if packet.body or packet.command.operation != commands.identify(
            packet.method, packet.path, packet.command
        ):
            raise HTTPException(400, "Command does not match request")


class ConnectRequest(RequestBase):
    data: fnt.ConnectRequest


class DisconnectRequest(RequestBase):
    data: fnt.DisconnectRequest


class KeepAliveRequest(RequestBase):
    data: fnt.KeepAliveRequest


class AuthorizeRequest(RequestBase):
    data: fnt.AuthorizeRequest


class EchoRequest(RequestBase):
    data: fnt.EchoRequest


class EndSessionRequest(RequestBase):
    data: fnt.EndSessionRequest


class LogoutRequest(RequestBase):
    data: fnt.LogoutRequest


class ChatRequest(RequestBase):
    data: fnt.ChatRequest


class ListChannelsRequest(RequestBase):
    data: fnt.ListChannelsRequest


class ListChannelsExtraRequest(RequestBase):
    data: fnt.ListChannelsExtraRequest


class JoinChannelRequest(RequestBase):
    data: fnt.JoinChannelRequest


class ListPlayersRequest(RequestBase):
    data: fnt.ListPlayersRequest


class ListPlayersExtraRequest(RequestBase):
    data: fnt.ListPlayersExtraRequest


class CreateGameRequest(RequestBase):
    data: fnt.CreateGameRequest


class JoinGameRequest(RequestBase):
    data: fnt.JoinGameRequest


class ReportGameRequest(RequestBase):
    data: fnt.ReportGameRequest


class ListGamesRequest(RequestBase):
    data: fnt.ListGamesRequest


class ListGamesExtraRequest(RequestBase):
    data: fnt.ListGamesExtraRequest


class CreateClanRequest(RequestBase):
    data: fnt.CreateClanRequest


class GetMyClanRequest(RequestBase):
    data: fnt.GetMyClanRequest


class GetClanRequest(RequestBase):
    data: fnt.GetClanRequest


class GetPlayerRequest(RequestBase):
    data: fnt.GetPlayerRequest


class ServerVersionRequest(RequestBase):
    data: fnt.ServerVersionRequest


class LocationsRequest(RequestBase):
    data: fnt.LocationsRequest


class GetPolicyRequest(RequestBase):
    data: fnt.GetPolicyRequest


class FilterTextRequest(RequestBase):
    data: fnt.FilterTextRequest


class Directory8E01Request(RequestBase):
    data: fnt.Directory8E01Request


class Directory9601Request(RequestBase):
    data: fnt.Directory9601Request


class Directory1101Request(RequestBase):
    data: fnt.Directory1101Request


class Directory0B04Request(RequestBase):
    data: fnt.Directory0B04Request


class Directory5001Request(RequestBase):
    data: fnt.Directory5001Request


class Directory4E01Request(RequestBase):
    data: fnt.Directory4E01Request


class DirectoryD601Request(RequestBase):
    data: fnt.DirectoryD601Request


class Directory0F04Request(RequestBase):
    data: fnt.Directory0F04Request


class Directory6401Request(RequestBase):
    data: fnt.Directory6401Request


class Directory7A01Request(RequestBase):
    data: fnt.Directory7A01Request


class Directory7E01Request(RequestBase):
    data: fnt.Directory7E01Request


class Directory4C01Request(RequestBase):
    data: fnt.Directory4C01Request


class DirectoryD201Request(RequestBase):
    data: fnt.DirectoryD201Request


class Directory0D04Request(RequestBase):
    data: fnt.Directory0D04Request


class DirectoryF101Request(RequestBase):
    data: fnt.DirectoryF101Request


class Directory1204Request(RequestBase):
    data: fnt.Directory1204Request
