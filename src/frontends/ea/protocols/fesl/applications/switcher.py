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
        CommandName.GETENTITLEMENTS: handlers.GetEntitlementsHandler,
        CommandName.GETENTITLEMENTCOUNT: handlers.GetEntitlementCountHandler,
        CommandName.HELLO: handlers.HelloHandler,
        CommandName.GOODBYE: handlers.GoodbyeHandler,
        CommandName.GETPINGSITES: handlers.GetPingSitesHandler,
        CommandName.GETTELEMETRYTOKEN: handlers.GetTelemetryTokenHandler,
        CommandName.LOGIN: handlers.LoginHandler,
        CommandName.GAMESPYPREAUTH: handlers.GameSpyPreAuthHandler,
        CommandName.GETPERSONAS: handlers.GetPersonasHandler,
        CommandName.LOGINPERSONA: handlers.LoginPersonaHandler,
        CommandName.GETACCOUNT: handlers.GetAccountHandler,
        CommandName.ENTITLEGAME: handlers.EntitleGameHandler,
        CommandName.ENTITLEUSER: handlers.EntitleUserHandler,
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
