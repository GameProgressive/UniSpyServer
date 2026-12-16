from frontends.library.transport.dispatch import RoutedSwitcher

from ..abstractions.contracts import RequestBase
from ..contracts.wire import exchange
from .handlers import TonyHawkHandler


class Switcher(RoutedSwitcher):
    listener = staticmethod(RequestBase.listener)
    codec = staticmethod(exchange)
    handler_type = TonyHawkHandler
