from frontends.library.transport.dispatch import RoutedSwitcher

from ..abstractions.contracts import RequestBase
from ..contracts.wire import exchange
from .handlers import CNCManglerHandler


class Switcher(RoutedSwitcher):
    listener = staticmethod(RequestBase.listener)
    codec = staticmethod(exchange)
    handler_type = CNCManglerHandler
