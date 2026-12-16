from ..aggregates.enums import CommandName
from ..aggregates.exceptions import ProtocolError
from . import handlers


class Switcher:
    handlers = {
        CommandName.CONNECT: handlers.ConnectHandler,
        CommandName.DISCONNECT: handlers.DisconnectHandler,
        CommandName.KEEPALIVE: handlers.KeepAliveHandler,
        CommandName.BINDADDRESS: handlers.BindAddressHandler,
        CommandName.LOGOUT: handlers.LogoutHandler,
        CommandName.LOGIN: handlers.LoginHandler,
        CommandName.CREATEACCOUNT: handlers.CreateAccountHandler,
        CommandName.ADDFRIEND: handlers.AddFriendHandler,
        CommandName.REMOVEFRIEND: handlers.RemoveFriendHandler,
        CommandName.BLOCKUSER: handlers.BlockUserHandler,
        CommandName.UNBLOCKUSER: handlers.UnblockUserHandler,
        CommandName.LISTSERVERS: handlers.ListServersHandler,
        CommandName.LISTWORLDS: handlers.ListWorldsHandler,
        CommandName.GETPEERADDRESS: handlers.GetPeerAddressHandler,
        CommandName.GETTICKET: handlers.GetTicketHandler,
        CommandName.UNSUPPORTED: handlers.UnsupportedHandler,
        CommandName.INVALID: handlers.InvalidHandler,
    }

    @classmethod
    def dispatch(cls, operation, name, packet, command, send, prefix):
        handler = cls.handlers.get(operation)
        if handler is None:
            raise ProtocolError("Unknown operation")
        return handler(send).dispatch(operation, name, packet, command, prefix)
