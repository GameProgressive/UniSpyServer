from core.contracts.routes import route_for

from ..contracts.wire import exchange
from .handlers import DLS1Handler


class Switcher:
    @staticmethod
    def dispatch(name, packet, send):
        return exchange(
            name, packet, route_for(name, packet), DLS1Handler(send).dispatch
        )
