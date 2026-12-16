from core.contracts.routes import route_for
from frontends.library.transport.dispatch import PacketSwitcher

from ..abstractions.contracts import RequestBase
from ..contracts.wire import exchange
from .handlers import PokemonGlobalTerminalHandler


class Switcher(PacketSwitcher):
    def _process_raw_request(self):
        name = RequestBase.listener(self.name).value
        packet = self.packet
        return exchange(
            name,
            packet,
            route_for(name, packet),
            self.command(PokemonGlobalTerminalHandler).dispatch,
        )
