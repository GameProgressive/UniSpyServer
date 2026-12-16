import abc
import math
import socket
import socketserver
import threading
from collections.abc import Callable

from core.listener import LogWriter, ServerConfig
from frontends.library.abstractions.client import ClientBase


class ServerParams:
    config: ServerConfig
    logger: LogWriter
    client_cls: type[ClientBase]

    def __init__(
        self,
        config: ServerConfig,
        client_cls: type[ClientBase],
        logger: LogWriter,
        *,
        max_workers: int = 256,
        drain_grace_secs: float = 0,
        on_drain_timeout: Callable[[], None] | None = None,
    ) -> None:
        if not isinstance(max_workers, int) or max_workers < 1:
            raise ValueError("max_workers must be a positive integer")
        if not math.isfinite(drain_grace_secs) or drain_grace_secs < 0:
            raise ValueError("drain_grace_secs must be finite and nonnegative")
        self.max_workers = max_workers
        self.drain_grace_secs = drain_grace_secs
        self.on_drain_timeout = on_drain_timeout
        assert isinstance(config, ServerConfig)
        assert issubclass(client_cls, ClientBase)
        self.config = config
        self.logger = logger
        self.client_cls = client_cls


class ConnectionBase:
    remote_ip: str
    remote_port: int
    handler: socketserver.BaseRequestHandler
    _client: ClientBase
    ip_endpoint: str
    """
    <ip>:<port> string
    """
    unispy_param: ServerParams

    def __init__(
        self, handler: socketserver.BaseRequestHandler, param: ServerParams
    ) -> None:
        super().__init__()
        self.handler = handler
        self._attach(handler.client_address, param)

    def _attach(self, address, param: ServerParams):
        self.unispy_param = param
        self.remote_ip = address[0]
        self.remote_port = int(address[1])
        self.ip_endpoint = f"{self.remote_ip}:{self.remote_port}"
        self._client = self.unispy_param.client_cls(
            self, self.unispy_param.config, self.unispy_param.logger
        )

    def on_received(self, data: bytes) -> None:
        self._client.on_received(data)

    @abc.abstractmethod
    def send(self, data: object) -> None:
        raise NotImplementedError


class UdpConnectionBase(ConnectionBase):
    pass


class TcpConnectionBase(ConnectionBase):
    @abc.abstractmethod
    def on_connected(self):
        pass

    @abc.abstractmethod
    def on_disconnected(self):
        pass

    @abc.abstractmethod
    def disconnect(self):
        pass


class HttpConnectionBase(TcpConnectionBase):
    pass


class NetworkServiceBase:
    _server: socketserver.BaseServer
    unispy_param: ServerParams

    def __init__(self, param: ServerParams) -> None:
        self.unispy_param = param
        self.connection_pool = {}

        self._thread = None

    def start(self):
        if self._thread is None:
            self._thread = threading.Thread(
                target=self._server.serve_forever, kwargs={"poll_interval": 0.1}
            )
            self._thread.start()

    def stop(self):
        if self._thread is not None:
            self._server.shutdown()
            self._thread.join()
            self._thread = None
        try:
            if isinstance(self._server, WorkerMixin):
                self._server.disconnect_all()
        finally:
            self._server.server_close()


class WorkerMixin(socketserver.ThreadingMixIn):
    """Bound workers per listener and wake blocked readers before joining."""

    daemon_threads = False
    idle_timeout = 300
    max_workers = 256
    drain_grace_secs = 0.0

    def __init__(self, *args, **kwargs):
        self._on_drain_timeout: Callable[[], None] | None = None
        params = getattr(self, "unispy_param", None)
        if isinstance(params, ServerParams):
            self.max_workers = params.max_workers
            self.drain_grace_secs = params.drain_grace_secs
            self._on_drain_timeout = params.on_drain_timeout
            if ":" in params.config.listening_address:
                self.address_family = socket.AF_INET6
        self._active: set[socket.socket] = set()
        self._workers = 0
        self._drain = threading.Condition()
        super().__init__(*args, **kwargs)

    def process_request(self, request, client_address):
        with self._drain:
            if self._workers >= self.max_workers:
                assert isinstance(self, socketserver.BaseServer)
                self.shutdown_request(request)
                return
            self._workers += 1
            if isinstance(request, socket.socket):
                self._active.add(request)
        try:
            if isinstance(request, socket.socket):
                request.settimeout(self.idle_timeout)
            super().process_request(request, client_address)
        except Exception:
            self._release(request)
            raise

    def _release(self, request):
        with self._drain:
            if isinstance(request, socket.socket):
                self._active.discard(request)
            self._workers -= 1
            if not self._workers:
                self._drain.notify_all()

    def process_request_thread(self, request, client_address):
        from frontends.library.network.backend_client import backend

        try:
            super().process_request_thread(request, client_address)
        finally:
            self._release(request)
            backend.close()

    def disconnect_all(self):
        # The accept loop has ended. Give all outstanding requests one shared
        # deadline, then interrupt any remaining socket reads before joining.
        with self._drain:
            if self._drain.wait_for(lambda: self._workers == 0, self.drain_grace_secs):
                return
            sockets = tuple(self._active)
        # The hook can release protocol-owned resources such as upstream sockets.
        # Workers must remain free to finish while this hook runs.
        try:
            if self._on_drain_timeout is not None:
                self._on_drain_timeout()
        finally:
            for sock in sockets:
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
