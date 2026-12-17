from frontends.library.transport.dispatch import RoutedSwitcher

from ..abstractions.contracts import RequestBase
from ..contracts.wire import exchange
from .handlers import BrigadesHandler


class Switcher(RoutedSwitcher):
    listener = staticmethod(RequestBase.parse_listener)
    codec = staticmethod(exchange)
    handler_type = BrigadesHandler
