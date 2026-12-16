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
        CommandName.GETUNIVERSEINFORMATION: handlers.GetUniverseInformationHandler,
        CommandName.GETSTATS: handlers.GetStatsHandler,
        CommandName.UPDATESTATS: handlers.UpdateStatsHandler,
        CommandName.GETACCOUNT: handlers.GetAccountHandler,
        CommandName.FINDACCOUNT: handlers.FindAccountHandler,
        CommandName.GETLEADERBOARD: handlers.GetLeaderboardHandler,
        CommandName.GETCLAN: handlers.GetClanHandler,
        CommandName.GETCLANMEMBERS: handlers.GetClanMembersHandler,
        CommandName.ANNOUNCEMENTS: handlers.AnnouncementsHandler,
        CommandName.UNIVERSESTATUS: handlers.UniverseStatusHandler,
        CommandName.UNKNOWNRESOURCE: handlers.UnknownResourceHandler,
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
