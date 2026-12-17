from frontends.library.transport.dispatch import RoutedSwitcher

from ..abstractions.contracts import RequestBase
from ..contracts.wire import exchange
from .handlers import Direct2GameHandler


class Switcher(RoutedSwitcher):
    listener = staticmethod(RequestBase.parse_listener)
    codec = staticmethod(exchange)
    handler_type = Direct2GameHandler
