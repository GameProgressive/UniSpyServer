from ..aggregates.enums import CommandName
from ..aggregates.exceptions import ProtocolError
from . import handlers


class Switcher:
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

    @classmethod
    def dispatch(cls, operation, name, packet, command, send, prefix):
        handler = cls.handlers.get(operation)
        if handler is None:
            raise ProtocolError("Unknown operation")
        return handler(send).dispatch(operation, name, packet, command, prefix)
