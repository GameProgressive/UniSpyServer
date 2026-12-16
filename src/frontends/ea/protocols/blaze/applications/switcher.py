from core.contracts.routes import route_for
from frontends.library.transport.dispatch import PacketSwitcher

from ..abstractions.contracts import RequestBase
from ..contracts.wire import exchange
from .handlers import BlazeRedirectorHandler


class Switcher(PacketSwitcher):
    def _process_raw_request(self):
        name = RequestBase.listener(self.name).value
        packet = self.packet
        handler = self.command(BlazeRedirectorHandler)

        def call(clean, command=None):
            fields = clean.model_dump(mode="json")
            fields["listener"] = name
            if command is not None:
                fields["command"] = command.model_dump(mode="json")
            return handler.dispatch(route_for(name, clean), fields)

        return exchange(name, packet, call)
