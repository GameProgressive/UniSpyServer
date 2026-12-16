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

    def handle(self):
        name, packet = self.name, self.packet
        from frontends.ea.library.frames import dispatch

        return dispatch(name, packet, self)

    def invoke(self, operation, name, packet, command, prefix):
        listener = RequestBase.listener(name)
        name = listener.value
        handler = self.handlers.get(operation)
        if handler is None:
            raise ProtocolError("Unknown operation")
        return self.command(handler).dispatch(operation, name, packet, command, prefix)
