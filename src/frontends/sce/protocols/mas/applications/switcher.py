from ..aggregates.enums import CommandName
from ..aggregates.exceptions import ProtocolError
from . import handlers


class Switcher:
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

    @classmethod
    def dispatch(cls, operation, name, packet, command, send, prefix):
        handler = cls.handlers.get(operation)
        if handler is None:
            raise ProtocolError("Unknown operation")
        return handler(send).dispatch(operation, name, packet, command, prefix)
