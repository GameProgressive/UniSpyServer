from frontends.library.transport.dispatch import PacketSwitcher

from ..abstractions.contracts import RequestBase
from ..aggregates.enums import CommandName
from ..aggregates.exceptions import ProtocolError
from . import handlers


class Switcher(PacketSwitcher):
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

    def handle(self):
        name, packet = self.name, self.packet
        from frontends.sce.library.medius.session import exchange

        return exchange(name, packet, self, self.channels)

    def invoke(self, operation, name, packet, command, prefix):
        listener = RequestBase.listener(name)
        if command.tag == 11:
            from frontends.sce.library.medius.application import decode

            command = decode(command, operation)
        name = listener.value
        handler = self.handlers.get(operation)
        if handler is None:
            raise ProtocolError("Unknown operation")
        return self.command(handler).dispatch(operation, name, packet, command, prefix)
