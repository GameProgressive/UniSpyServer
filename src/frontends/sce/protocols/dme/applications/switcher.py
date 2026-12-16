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

    def handle(self):
        name, packet = self.name, self.packet
        from frontends.sce.library.medius.session import exchange

        return exchange(name, packet, self, self.channels)

    def invoke(self, operation, name, packet, command, prefix):
        listener = RequestBase.listener(name)
        if command.tag not in (-1, 5):
            from frontends.sce.library.medius.application import decode

            command = decode(command, operation)
        name = listener.value
        handler = self.handlers.get(operation)
        if handler is None:
            raise ProtocolError("Unknown operation")
        return self.command(handler).dispatch(operation, name, packet, command, prefix)
