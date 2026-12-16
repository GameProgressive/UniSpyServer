from ..aggregates.enums import CommandName
from ..aggregates.exceptions import ProtocolError
from . import handlers


class Switcher:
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

    @classmethod
    def dispatch(cls, operation, name, packet, command, send, prefix):
        handler = cls.handlers.get(operation)
        if handler is None:
            raise ProtocolError("Unknown operation")
        return handler(send).dispatch(operation, name, packet, command, prefix)
