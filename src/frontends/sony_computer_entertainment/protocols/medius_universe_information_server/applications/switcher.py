from core.contracts.routes import SCE_MUIS
from core.contracts.sony_computer_entertainment import (
    medius_universe_information_server_commands as muis_commands,
)
from frontends.library.transport.dispatch import OperationSwitcher

from ..abstractions.contracts import RequestBase
from ..aggregates.enums import CommandName
from ..aggregates.exceptions import ProtocolError
from ..contracts.routing import identify
from . import handlers


class Switcher(OperationSwitcher):
    identify = staticmethod(identify)
    api = muis_commands
    prefix = SCE_MUIS
    listener = staticmethod(RequestBase.listener)
    protocol_error = ProtocolError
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

            invalid = operation == "GetUniverseInformation" and (
                len(command.payload) < 38 or command.code != 51201
            )
            command = decode(command, operation)
            command.application.malformed |= invalid
        return command
