"""Per-listener state shared by workers, never stored on client classes."""

from ..abstractions.connections import ServerParams
from ..transport.peers import Peers
from .http_wire import RateLimit
from .tls.acceptor import TlsAcceptor


class ListenerParams(ServerParams):
    def __init__(
        self,
        config,
        client_cls,
        logger,
        rate: RateLimit,
        peers: Peers,
        tls: TlsAcceptor | None,
    ):
        super().__init__(config, client_cls, logger)
        self.rate = rate
        self.peers = peers
        self.tls = tls


def listener_params(params: ServerParams) -> ListenerParams:
    if not isinstance(params, ListenerParams):
        raise TypeError("Expected per-listener worker parameters")
    return params
