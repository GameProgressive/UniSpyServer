from frontends.nintendo_wifi_connection.transport import (
    TerminalClient as ProtocolClient,
)

from .switcher import Switcher


class Client(ProtocolClient):
    switcher_type = Switcher
