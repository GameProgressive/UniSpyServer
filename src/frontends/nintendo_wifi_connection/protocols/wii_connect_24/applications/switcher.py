from frontends.nintendo_wifi_connection.transport import ConsoleSwitcher

from ..abstractions.contracts import RequestBase
from ..contracts.wire import exchange
from .handlers import WiiConnect24Handler


class Switcher(ConsoleSwitcher):
    listener = staticmethod(RequestBase.listener)
    codec = staticmethod(exchange)
    handler_type = WiiConnect24Handler
