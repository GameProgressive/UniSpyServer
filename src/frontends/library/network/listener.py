"""Shared transport and lifecycle for gateway protocol listeners."""

from contextlib import ExitStack

from core.configs import CONFIG
from core.contracts.listeners import ENDPOINTS, Endpoint

from ..abstractions.connections import (
    NetworkServiceBase,
    ServerParams,
    WorkerMixin,
)
from ..abstractions.server_launcher import ServiceBase as BaseService
from ..transport.gateway import GatewayClient
from .http_wire import RateLimit
from .parameters import ListenerParams
from .stream import Connection, Datagram, Peers
from .tcp_handler import SSLService as BaseSSLService
from .tcp_handler import TcpService as BaseTcpService
from .tls.acceptor import TlsAcceptor
from .udp_handler import FullDatagramServer
from .udp_handler import UdpService as BaseUdpService


class TcpService(BaseTcpService):
    handler_cls = Connection


class SSLService(BaseSSLService):
    handler_cls = Connection


class UdpService(BaseUdpService):
    handler_cls = Datagram

    server_cls = FullDatagramServer

    def __init__(self, param: ServerParams):
        self.extra = ExitStack()
        super().__init__(param)

    def bind_peers(self, peers: Peers, spec: Endpoint):
        assert isinstance(self._server, FullDatagramServer)
        self.extra.callback(
            peers.bind(spec, self._server.socket, self._server.unispy_param.logger)
        )

    def stop(self):
        try:
            super().stop()
        finally:
            self.extra.close()


class ServiceBase(BaseService):
    requests_per_second: int | None = None

    @staticmethod
    def tls_for(spec: Endpoint) -> TlsAcceptor | None:
        return None

    def __init__(
        self,
        config_name: str,
        client_cls: type[GatewayClient],
        network_server_cls: type[NetworkServiceBase],
        *,
        routing: Peers | None = None,
    ):
        self.routing = routing if routing is not None else Peers()
        if CONFIG.servers[config_name].server_name != config_name:
            raise ValueError(f"Incorrect server_name for {config_name}")
        super().__init__(
            config_name=config_name,
            client_cls=client_cls,
            network_server_cls=network_server_cls,
        )
        if self.shared_params is not None:
            return
        server = self._network_server._server
        assert isinstance(server, WorkerMixin)
        server.idle_timeout = 30
        if isinstance(self._network_server, UdpService):
            try:
                self._network_server.bind_peers(self.routing, ENDPOINTS[config_name])
            except Exception:
                self._network_server.stop()
                raise

    def _server_params(self) -> ListenerParams:
        spec = ENDPOINTS[self.config.server_name]
        limit = self.requests_per_second or (1024 if spec.transport == "udp" else 120)
        return ListenerParams(
            self.config,
            self._client_cls,
            self._logger,
            RateLimit(limit),
            self.routing,
            self.tls_for(spec),
        )
