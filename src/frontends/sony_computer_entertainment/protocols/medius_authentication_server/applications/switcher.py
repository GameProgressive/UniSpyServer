from core.contracts.routes import SCE_MAS
from core.contracts.sony_computer_entertainment import (
    medius_authentication_server_commands as mas_commands,
)
from frontends.library.transport.dispatch import OperationSwitcher

from ..abstractions.contracts import RequestBase
from ..aggregates.enums import CommandName
from ..aggregates.exceptions import ProtocolError
from ..contracts.routing import identify
from . import handlers


class Switcher(OperationSwitcher):
    identify = staticmethod(identify)
    api = mas_commands
    prefix = SCE_MAS
    listener = staticmethod(RequestBase.listener)
    protocol_error = ProtocolError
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

    def _process_raw_request(self):
        name, packet = self.name, self.packet
        from frontends.sony_computer_entertainment.library.medius.session import (
            exchange,
        )

        return exchange(name, packet, self, self.channels)

    def decode_command(self, operation, command):
        if command.tag == 11:
            from frontends.sony_computer_entertainment.library.medius.application import (
                decode,
            )

            minimum = {
                "BeginSession": 30,
                "ConfirmSession": 50,
                "ServerVersion": 40,
                "GetMyAddress": 40,
                "CreateAccount": 110,
                "Login": 104,
                "Logout": 40,
                "EndSession": 40,
            }.get(operation, 0)
            short = len(command.payload) < minimum
            command = decode(command, operation)
            command.application.malformed |= short
        return command
