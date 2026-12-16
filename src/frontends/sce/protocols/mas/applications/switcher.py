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
        CommandName.BEGINSESSION: handlers.BeginSessionHandler,
        CommandName.CONFIRMSESSION: handlers.ConfirmSessionHandler,
        CommandName.SERVERVERSION: handlers.ServerVersionHandler,
        CommandName.GETMYADDRESS: handlers.GetMyAddressHandler,
        CommandName.CREATEACCOUNT: handlers.CreateAccountHandler,
        CommandName.LOGIN: handlers.LoginHandler,
        CommandName.LOGOUT: handlers.LogoutHandler,
        CommandName.ENDSESSION: handlers.EndSessionHandler,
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
