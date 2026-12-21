from typing import TYPE_CHECKING

import frontends.gamespy.protocols.quic_relay.contracts.wire as wire
from frontends.library.abstractions.client import ClientBase

if TYPE_CHECKING:
    from .adapter import Availability, Game
    from .server import Server


class RelayClient(ClientBase):
    server: "Server"

    def receive(self, kind, role, payload):
        from .switcher import RelaySwitcher

        # Never include the HELLO transport key in network logs.
        self.dispatch_frame(
            b"" if kind == wire.HELLO else payload,
            switcher=RelaySwitcher(self, kind, role, payload),
        )


class GameClient(ClientBase):
    game: "Game"

    def receive(self, kind, data):
        from .switcher import GameSwitcher

        self.dispatch_frame(data, switcher=GameSwitcher(self, data, kind))


class QueryClient(ClientBase):
    listener: "Availability"

    def _create_switcher(self, buffer: bytes):
        from .switcher import QuerySwitcher

        return QuerySwitcher(self, buffer)
