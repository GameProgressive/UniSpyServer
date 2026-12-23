import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from core.contracts.http_data import HttpData

from ..abstractions.client import ClientBase
from ..abstractions.connections import (
    ConnectionBase,
    NetworkServiceBase,
    ServerParams,
    WorkerMixin,
)
from .tls.acceptor import TlsAcceptor
from .tls.config import TlsConfig
from .traffic import traffic_client


class HttpConnection(ConnectionBase):
    def dispatch(self) -> None:
        assert isinstance(self._client, HttpClient)
        assert isinstance(self.handler, HttpHandler)
        try:
            self._client.on_connected()
            with traffic_client(self._client):
                self._client.log_network_receving(
                    f"{self.handler.command} {self.handler.path.partition('?')[0]}"
                )
                self._client.on_http_request(self.handler)
        finally:
            self._client.on_disconnected()

    def send(self, data: object) -> None:
        assert isinstance(data, HttpData)
        assert isinstance(self.handler, BaseHTTPRequestHandler)
        self.handler.send_response(200)
        if data.headers is not None:
            for key, value in data.headers.items():
                self.handler.send_header(key, str(value))
        self.handler.end_headers()
        body_bytes = data.body.encode()
        self.handler.wfile.write(body_bytes)
        self.handler.wfile.flush()
        self.handler.close_connection = True


class HttpHandler(BaseHTTPRequestHandler):
    conn: HttpConnection
    protocol_version = "HTTP/1.0"

    def _dispatch(self) -> None:
        assert isinstance(self.server, _ThreadingHTTPServer)
        self.conn = HttpConnection(self, self.server.unispy_param)
        self.conn.dispatch()

    do_GET = do_POST = do_HEAD = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _dispatch

    def read_body(self, limit: int) -> bytes:
        # Require an unambiguous length for bounded reads.
        values = self.headers.get_all("Content-Length", [])
        if len(values) != 1 or "Transfer-Encoding" in self.headers:
            raise ValueError("Expected a single content length")
        value = values[0].strip()
        if not value.isascii() or not value.isdecimal():
            raise ValueError("Invalid content length")
        if len(value) > 10 or int(value) > limit:
            raise OverflowError("Request exceeds body size limit")
        length = int(value)
        data = self.rfile.read(length)
        if len(data) != length:
            raise ValueError("Incomplete request body")
        return data

    def log_message(self, format, *args):
        """
        override BaseHTTPRequestHandler to not print any log
        """


class HttpClient(ClientBase):
    def on_http_request(self, handler: HttpHandler) -> None:
        if handler.command != "POST":
            handler.send_error(405)
            return
        try:
            data = handler.read_body(32 * 1024**2)
        except ValueError:
            handler.send_error(400)
            return
        except OverflowError:
            handler.send_error(413)
            return
        self.on_received(data)


class _ThreadingHTTPServer(WorkerMixin, ThreadingHTTPServer):
    unispy_param: ServerParams

    def __init__(
        self,
        unispy_param: ServerParams,
        RequestHandlerClass,
        tls: TlsAcceptor | None = None,
    ) -> None:
        self.tls = tls
        self.unispy_param = unispy_param
        server_address = (
            self.unispy_param.config.listening_address,
            self.unispy_param.config.listening_port,
        )
        self.allow_reuse_address = True
        super().__init__(server_address, RequestHandlerClass, bind_and_activate=True)

    def finish_request(self, request, client_address) -> None:
        if self.tls is None:
            return super().finish_request(request, client_address)
        assert isinstance(request, socket.socket)
        self.tls.dispatch(request, client_address, self)


class HttpService(NetworkServiceBase):
    handler_cls: type[HttpHandler] = HttpHandler

    def __init__(self, param: ServerParams, *, tls: TlsAcceptor | None = None) -> None:
        super().__init__(param)
        self._server = _ThreadingHTTPServer(param, self.handler_cls, tls)


class HttpsService(HttpService):
    def __init__(self, param: ServerParams, *, tls: TlsAcceptor | None = None) -> None:
        if tls is None:
            tls = TlsAcceptor(
                TlsConfig.shared(param.config.server_name.upper(), allow_legacy=True)
            )
        super().__init__(param, tls=tls)
