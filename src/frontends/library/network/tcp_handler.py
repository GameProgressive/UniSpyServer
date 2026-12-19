"""TCP transport. Each raw chunk goes to the protocol's connection class."""

import socket
import socketserver

from core.listener import format_event

from ..abstractions.connections import (
    NetworkServiceBase,
    ServerParams,
    TcpConnectionBase,
    WorkerMixin,
)
from . import DATA_SIZE
from .parameters import ListenerParams
from .tls.acceptor import TlsAcceptor
from .tls.config import TlsConfig


class TcpConnection(TcpConnectionBase):
    def send(self, data: object) -> None:
        if not isinstance(data, bytes):
            raise TypeError("TCP requires a byte buffer")
        sock: socket.socket = self.handler.request
        sock.sendall(data)

    def on_connected(self) -> None:
        self._client.on_connected()

    def on_disconnected(self) -> None:
        self._client.on_disconnected()

    def disconnect(self) -> None:
        sock: socket.socket = self.handler.request
        sock.close()


class _ThreadingTcpServer(WorkerMixin, socketserver.ThreadingTCPServer):
    allow_reuse_address = True

    def __init__(
        self,
        unispy_param: ServerParams,
        RequestHandlerClass,
        tls: TlsAcceptor | None = None,
    ) -> None:
        self.tls = tls
        self.unispy_param = unispy_param
        config = unispy_param.config
        super().__init__(
            (config.listening_address, config.listening_port), RequestHandlerClass
        )

    def finish_request(self, request, client_address) -> None:
        params = self.unispy_param
        if isinstance(params, ListenerParams) and not params.rate.accept(
            client_address[0]
        ):
            return
        if self.tls is None:
            return super().finish_request(request, client_address)
        assert isinstance(request, socket.socket)
        self.tls.dispatch(request, client_address, self)


class TcpHandler(socketserver.BaseRequestHandler):
    request: socket.socket
    connection_cls: type[TcpConnection] = TcpConnection

    def handle(self) -> None:
        assert isinstance(self.server, _ThreadingTcpServer)
        self.conn = self.connection_cls(self, self.server.unispy_param)
        try:
            self.conn.on_connected()
            while data := self.request.recv(DATA_SIZE):
                self.conn.on_received(data)
        except (ConnectionResetError, TimeoutError):
            pass
        except Exception as exc:
            self.conn.unispy_param.logger.error(
                format_event(
                    "error",
                    f"TCP handler failed ({type(exc).__name__})",
                    prefix=f"[{self.conn.ip_endpoint}]",
                )
            )
        finally:
            self.conn.on_disconnected()


class TcpService(NetworkServiceBase):
    handler_cls: type[socketserver.BaseRequestHandler] = TcpHandler

    def __init__(self, param: ServerParams, *, tls: TlsAcceptor | None = None) -> None:
        super().__init__(param)
        if tls is None and isinstance(param, ListenerParams):
            tls = param.tls
        self._server = _ThreadingTcpServer(param, self.handler_cls, tls)


class SSLService(TcpService):
    def __init__(self, param: ServerParams, *, tls: TlsAcceptor | None = None) -> None:
        if tls is None and isinstance(param, ListenerParams):
            tls = param.tls
            if tls is None:
                raise ValueError("SSLService requires a TLS policy")
        if tls is None:
            tls = TlsAcceptor(
                TlsConfig.shared(param.config.server_name.upper(), allow_legacy=True)
            )
        super().__init__(param, tls=tls)
