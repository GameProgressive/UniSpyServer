from core.contracts.routes import SCE_MLS
from core.contracts.sony_computer_entertainment import (
    medius_lobby_server_commands as mls_commands,
)
from frontends.library.transport.dispatch import OperationSwitcher

from ..abstractions.contracts import RequestBase
from ..aggregates.enums import CommandName
from ..aggregates.exceptions import ProtocolError
from ..contracts.routing import identify
from . import handlers


class Switcher(OperationSwitcher):
    identify = staticmethod(identify)
    api = mls_commands
    prefix = SCE_MLS
    listener = staticmethod(RequestBase.listener)
    protocol_error = ProtocolError
    handlers = {
        CommandName.CONNECT: handlers.ConnectHandler,
        CommandName.DISCONNECT: handlers.DisconnectHandler,
        CommandName.KEEPALIVE: handlers.KeepAliveHandler,
        CommandName.AUTHORIZE: handlers.AuthorizeHandler,
        CommandName.ECHO: handlers.EchoHandler,
        CommandName.ENDSESSION: handlers.EndSessionHandler,
        CommandName.LOGOUT: handlers.LogoutHandler,
        CommandName.CHAT: handlers.ChatHandler,
        CommandName.LISTCHANNELS: handlers.ListChannelsHandler,
        CommandName.LISTCHANNELSEXTRA: handlers.ListChannelsExtraHandler,
        CommandName.JOINCHANNEL: handlers.JoinChannelHandler,
        CommandName.LISTPLAYERS: handlers.ListPlayersHandler,
        CommandName.LISTPLAYERSEXTRA: handlers.ListPlayersExtraHandler,
        CommandName.CREATEGAME: handlers.CreateGameHandler,
        CommandName.JOINGAME: handlers.JoinGameHandler,
        CommandName.REPORTGAME: handlers.ReportGameHandler,
        CommandName.LISTGAMES: handlers.ListGamesHandler,
        CommandName.LISTGAMESEXTRA: handlers.ListGamesExtraHandler,
        CommandName.CREATECLAN: handlers.CreateClanHandler,
        CommandName.GETMYCLAN: handlers.GetMyClanHandler,
        CommandName.GETCLAN: handlers.GetClanHandler,
        CommandName.GETPLAYER: handlers.GetPlayerHandler,
        CommandName.SERVERVERSION: handlers.ServerVersionHandler,
        CommandName.LOCATIONS: handlers.LocationsHandler,
        CommandName.GETPOLICY: handlers.GetPolicyHandler,
        CommandName.FILTERTEXT: handlers.FilterTextHandler,
        CommandName.DIRECTORY8E01: handlers.Directory8E01Handler,
        CommandName.DIRECTORY9601: handlers.Directory9601Handler,
        CommandName.DIRECTORY1101: handlers.Directory1101Handler,
        CommandName.DIRECTORY0B04: handlers.Directory0B04Handler,
        CommandName.DIRECTORY5001: handlers.Directory5001Handler,
        CommandName.DIRECTORY4E01: handlers.Directory4E01Handler,
        CommandName.DIRECTORYD601: handlers.DirectoryD601Handler,
        CommandName.DIRECTORY0F04: handlers.Directory0F04Handler,
        CommandName.DIRECTORY6401: handlers.Directory6401Handler,
        CommandName.DIRECTORY7A01: handlers.Directory7A01Handler,
        CommandName.DIRECTORY7E01: handlers.Directory7E01Handler,
        CommandName.DIRECTORY4C01: handlers.Directory4C01Handler,
        CommandName.DIRECTORYD201: handlers.DirectoryD201Handler,
        CommandName.DIRECTORY0D04: handlers.Directory0D04Handler,
        CommandName.DIRECTORYF101: handlers.DirectoryF101Handler,
        CommandName.DIRECTORY1204: handlers.Directory1204Handler,
    }

    def _process_raw_request(self):
        name, packet = self.name, self.packet
        from frontends.sony_computer_entertainment.library.medius.session import (
            exchange,
        )

        return exchange(name, packet, self, self.channels)

    def decode_command(self, operation, command):
        if command.tag == 11:
            from frontends.sony_computer_entertainment.library.medius.application import (
                decode,
            )

            minimum = (
                (
                    40
                    if operation
                    in (
                        "EndSession",
                        "Directory0B04",
                        "Directory1101",
                        "Logout",
                        "JoinChannel",
                        "ListGames",
                        "ListChannels",
                        "ListPlayers",
                        "GetPlayer",
                        "Chat",
                        "GetPolicy",
                        "Directory4C01",
                        "Directory4E01",
                        "Directory5001",
                        "CreateClan",
                        "Directory7A01",
                        "GetMyClan",
                        "Directory7E01",
                        "Locations",
                        "Directory8E01",
                        "Directory9601",
                        "FilterText",
                        "JoinGame",
                        "CreateGame",
                    )
                    else 23
                )
                if command.tag == 11
                else 0
            )
            minimum = {"GetPolicy": 46, "ReportGame": 386}.get(operation, minimum)
            short = len(command.payload) < minimum
            command = decode(command, operation)
            command.application.malformed |= short
        return command
