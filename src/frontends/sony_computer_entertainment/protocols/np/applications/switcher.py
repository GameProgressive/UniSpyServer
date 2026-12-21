from core.contracts.routes import SCE_NP
from core.contracts.sony_computer_entertainment import np_commands
from frontends.library.transport.dispatch import OperationSwitcher

from ..abstractions.contracts import RequestBase
from ..aggregates.enums import CommandName
from ..aggregates.exceptions import ProtocolError
from ..contracts.routing import identify
from . import handlers


class Switcher(OperationSwitcher):
    identify = staticmethod(identify)
    api = np_commands
    prefix = SCE_NP
    listener = staticmethod(RequestBase.listener)
    protocol_error = ProtocolError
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

    def _process_raw_request(self):
        name, packet = self.name, self.packet
        from ..contracts.wire import exchange

        return exchange(name, packet, self)
