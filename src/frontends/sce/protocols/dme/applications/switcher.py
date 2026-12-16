from ..aggregates.enums import CommandName
from ..aggregates.exceptions import ProtocolError
from . import handlers


class Switcher:
    handlers = {
        CommandName.CONNECT: handlers.ConnectHandler,
        CommandName.DISCONNECT: handlers.DisconnectHandler,
        CommandName.KEEPALIVE: handlers.KeepAliveHandler,
        CommandName.ECHO: handlers.EchoHandler,
        CommandName.ADMITSERVER: handlers.AdmitServerHandler,
        CommandName.ADMITPLAYER: handlers.AdmitPlayerHandler,
        CommandName.READY: handlers.ReadyHandler,
        CommandName.READYREQUIRE: handlers.ReadyRequireHandler,
        CommandName.READYTCP: handlers.ReadyTcpHandler,
        CommandName.SETRECEIVEFLAG: handlers.SetReceiveFlagHandler,
        CommandName.BROADCAST: handlers.BroadcastHandler,
        CommandName.UNICAST: handlers.UnicastHandler,
        CommandName.MULTICAST: handlers.MulticastHandler,
        CommandName.ENDGAME: handlers.EndGameHandler,
        CommandName.STARTGAME: handlers.StartGameHandler,
        CommandName.BEGINGAMESESSION: handlers.BeginGameSessionHandler,
        CommandName.ADDRESSPROBE: handlers.AddressProbeHandler,
        CommandName.BINDADDRESS: handlers.BindAddressHandler,
        CommandName.ECHODATAGRAM: handlers.EchoDatagramHandler,
        CommandName.BROADCASTDATAGRAM: handlers.BroadcastDatagramHandler,
        CommandName.UNICASTDATAGRAM: handlers.UnicastDatagramHandler,
        CommandName.MULTICASTDATAGRAM: handlers.MulticastDatagramHandler,
    }

    @classmethod
    def dispatch(cls, operation, name, packet, command, send, prefix):
        handler = cls.handlers.get(operation)
        if handler is None:
            raise ProtocolError("Unknown operation")
        return handler(send).dispatch(operation, name, packet, command, prefix)
