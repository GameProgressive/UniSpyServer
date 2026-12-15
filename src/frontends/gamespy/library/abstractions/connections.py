import abc
import socket
import socketserver
import threading

from frontends.gamespy.library.abstractions.client import ClientBase
from frontends.gamespy.library.configs import ServerConfig
from frontends.gamespy.library.log.log_manager import LogWriter


class ServerParams:
    config: ServerConfig
    logger: LogWriter
    client_cls: type[ClientBase]

    def __init__(
        self,
        config: ServerConfig,
        client_cls: type[ClientBase],
        logger: LogWriter,
    ) -> None:
        assert isinstance(config, ServerConfig)
        assert issubclass(client_cls, ClientBase)
        self.config = config
        self.logger = logger
        self.client_cls = client_cls


class ConnectionBase:
    remote_ip: str
    remote_port: int
    _is_started: bool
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
        self.unispy_param = param
        self.handler = handler
        self.remote_ip = handler.client_address[0]
        self.remote_port = int(handler.client_address[1])
        self.ip_endpoint = f"{self.remote_ip}:{self.remote_port}"
        self._client = self.unispy_param.client_cls(
            self, self.unispy_param.config, self.unispy_param.logger
        )
        self._is_started = False

    def on_received(self, data: bytes) -> None:
        self._client.on_received(data)

    @abc.abstractmethod
    def send(self, data: object) -> None:
        assert data is not None
        if not self._is_started:
            raise Exception("Server is not running.")
        assert isinstance(data, object)


class UcpConnectionBase(ConnectionBase):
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
        if isinstance(self._server, WorkerMixin):
            self._server.disconnect_all()
        self._server.server_close()


class WorkerMixin:
    """Bound workers per listener and wake blocked readers before joining."""
    daemon_threads = False
    idle_timeout = 300

    def __init__(self, *args, **kwargs):
        self._slots = threading.BoundedSemaphore(256)
        self._active = set()
        self._lock = threading.Lock()
        super().__init__(*args, **kwargs)

    def process_request(self, request, client_address):
        if not self._slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            if isinstance(request, socket.socket):
                request.settimeout(self.idle_timeout)
                with self._lock:
                    self._active.add(request)
            super().process_request(request, client_address)
        except Exception:
            self._release(request)
            raise

    def _release(self, request):
        if isinstance(request, socket.socket):
            with self._lock:
                self._active.discard(request)
        self._slots.release()

    def process_request_thread(self, request, client_address):
        from frontends.gamespy.library.network.backend_client import backend

        try:
            super().process_request_thread(request, client_address)
        finally:
            self._release(request)
            backend.close()

    def disconnect_all(self):
        with self._lock:
            for sock in self._active:
                try:
                    sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
