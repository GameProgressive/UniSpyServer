import frontends.gamespy.protocols.quic_relay.contracts.wire as wire
from frontends.library.transport.local import LocalSwitcher

from .client import GameClient, QueryClient, RelayClient
from .handlers import (
    AutoHandler,
    AvailabilityHandler,
    ForwardHandler,
    GameHandler,
    HelloHandler,
    NatHandler,
    NegotiationHandler,
    QueryHandler,
)


class RelaySwitcher(LocalSwitcher):
    def __init__(self, client, kind, role, payload):
        super().__init__(client, payload)
        self.kind = kind
        self.role = role

    def _process_raw_request(self):
        assert isinstance(self._client, RelayClient)
        server = self._client.server
        if self.kind == wire.HELLO:
            self.run(HelloHandler, server, self._raw_request)
        elif self.kind == wire.AVAILABLE:
            self.run(AvailabilityHandler, server, self.role, self._raw_request)
        elif self.kind in (wire.NAT, wire.AUTO, wire.GAME, wire.FRAGMENT):
            handler = {
                wire.NAT: NatHandler,
                wire.AUTO: AutoHandler,
                wire.GAME: ForwardHandler,
                wire.FRAGMENT: ForwardHandler,
            }[self.kind]
            self.run(handler, server, self.kind, self.role, self._raw_request)


class GameSwitcher(LocalSwitcher):
    def __init__(self, client, data, kind):
        super().__init__(client, data)
        self.kind = kind

    def _process_raw_request(self):
        assert isinstance(self._client, GameClient)
        handler = NegotiationHandler if self.kind == wire.NAT else GameHandler
        self.run(handler, self._client.game, self._raw_request)


class QuerySwitcher(LocalSwitcher):
    def _process_raw_request(self):
        assert isinstance(self._client, QueryClient)
        self.run(QueryHandler, self._client.listener, self._raw_request)
