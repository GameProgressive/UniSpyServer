from core.contracts.electronic_arts import fesl_commands
from core.contracts.routes import EA_FESL
from frontends.library.transport.dispatch import OperationSwitcher

from ..abstractions.contracts import RequestBase
from ..aggregates.enums import CommandName
from ..aggregates.exceptions import ProtocolError
from ..contracts.routing import identify
from . import handlers


class Switcher(OperationSwitcher):
    identify = staticmethod(identify)
    api = fesl_commands
    prefix = EA_FESL
    listener = staticmethod(RequestBase.listener)
    protocol_error = ProtocolError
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

    def _process_raw_request(self):
        name, packet = self.name, self.packet
        from frontends.electronic_arts.library.frames import dispatch

        return dispatch(name, packet, self)
