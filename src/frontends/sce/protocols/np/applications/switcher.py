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

    def handle(self):
        name, packet = self.name, self.packet
        from ..contracts.wire import exchange

        return exchange(name, packet, self)

    def invoke(self, operation, name, packet, command, prefix):
        listener = RequestBase.listener(name)
        name = listener.value
        handler = self.handlers.get(operation)
        if handler is None:
            raise ProtocolError("Unknown operation")
        return self.command(handler).dispatch(operation, name, packet, command, prefix)
