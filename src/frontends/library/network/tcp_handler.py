"""TCP transport. Each raw chunk goes to the protocol's connection class."""

import socket
import socketserver

from frontends.library.abstractions.connections import (
    NetworkServiceBase,
    ServerParams,
    TcpConnectionBase,
    WorkerMixin,
)
from frontends.library.network import DATA_SIZE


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

    def __init__(self, unispy_param: ServerParams, RequestHandlerClass) -> None:
        self.unispy_param = unispy_param
        config = unispy_param.config
        super().__init__(
            (config.listening_address, config.listening_port), RequestHandlerClass
        )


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
                f"TCP handler failed ({type(exc).__name__})"
            )
        finally:
            self.conn.on_disconnected()


class TcpService(NetworkServiceBase):
    handler_cls: type[socketserver.BaseRequestHandler] = TcpHandler

    def __init__(self, param: ServerParams) -> None:
        super().__init__(param)
        self._server = _ThreadingTcpServer(param, self.handler_cls)
