from core.contracts.electronic_arts import theater_commands
from core.contracts.routes import EA_THEATER
from frontends.library.transport.dispatch import OperationSwitcher

from ..abstractions.contracts import RequestBase
from ..aggregates.enums import CommandName
from ..aggregates.exceptions import ProtocolError
from ..contracts.routing import identify
from . import handlers


class Switcher(OperationSwitcher):
    identify = staticmethod(identify)
    api = theater_commands
    prefix = EA_THEATER
    listener = staticmethod(RequestBase.listener)
    protocol_error = ProtocolError
    handlers = {
        CommandName.CONNECT: handlers.ConnectHandler,
        CommandName.DISCONNECT: handlers.DisconnectHandler,
        CommandName.KEEPALIVE: handlers.KeepAliveHandler,
        CommandName.CREATEGAME: handlers.CreateGameHandler,
        CommandName.GETGAMEDATA: handlers.GetGameDataHandler,
        CommandName.UPDATEGAME: handlers.UpdateGameHandler,
        CommandName.ENTERGAME: handlers.EnterGameHandler,
        CommandName.UPDATEPLAYER: handlers.UpdatePlayerHandler,
        CommandName.PLAYERENTER: handlers.PlayerEnterHandler,
        CommandName.PLAYERLEAVE: handlers.PlayerLeaveHandler,
        CommandName.ECHO: handlers.EchoHandler,
        CommandName.PING: handlers.PingHandler,
        CommandName.HANDSHAKE: handlers.HandshakeHandler,
        CommandName.USER: handlers.UserHandler,
    }

    def _process_raw_request(self):
        name, packet = self.name, self.packet
        from frontends.electronic_arts.library.frames import dispatch

        return dispatch(name, packet, self)
