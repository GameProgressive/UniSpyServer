from core.contracts.routes import SCE_DME
from core.contracts.sony_computer_entertainment import dme_commands
from frontends.library.transport.dispatch import OperationSwitcher

from ..abstractions.contracts import RequestBase
from ..aggregates.enums import CommandName
from ..aggregates.exceptions import ProtocolError
from ..contracts.routing import identify
from . import handlers


class Switcher(OperationSwitcher):
    identify = staticmethod(identify)
    api = dme_commands
    prefix = SCE_DME
    listener = staticmethod(RequestBase.listener)
    protocol_error = ProtocolError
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

    def _process_raw_request(self):
        name, packet = self.name, self.packet
        from frontends.sony_computer_entertainment.library.medius.session import (
            exchange,
        )

        return exchange(name, packet, self, self.channels)

    def decode_command(self, operation, command):
        if command.tag not in (-1, 5):
            from frontends.sony_computer_entertainment.library.medius.application import (
                decode,
            )

            minimum = {
                "BindAddress": 17,
                "EndGame": 23,
                "StartGame": 58,
                "BeginGameSession": 78,
            }.get(operation, 0)
            short = len(command.payload) < minimum
            command = decode(command, operation)
            command.application.malformed |= short
        return command
