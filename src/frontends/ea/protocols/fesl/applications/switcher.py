from ..aggregates.enums import CommandName
from ..aggregates.exceptions import ProtocolError
from . import handlers


class Switcher:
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

    @classmethod
    def dispatch(cls, operation, name, packet, command, send, prefix):
        handler = cls.handlers.get(operation)
        if handler is None:
            raise ProtocolError("Unknown operation")
        return handler(send).dispatch(operation, name, packet, command, prefix)
