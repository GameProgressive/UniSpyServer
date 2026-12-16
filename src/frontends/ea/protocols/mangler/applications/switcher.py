from core.contracts.routes import route_for

from ..contracts.wire import exchange
from .handlers import CNCManglerHandler


class Switcher:
    @staticmethod
    def dispatch(name, packet, send):
        handler = CNCManglerHandler(send)

        def call(clean, command=None):
            fields = clean.model_dump(mode="json")
            fields["listener"] = name
            if command is not None:
                fields["command"] = command.model_dump(mode="json")
            return handler.dispatch(route_for(name, clean), fields)

        return exchange(name, packet, call)
