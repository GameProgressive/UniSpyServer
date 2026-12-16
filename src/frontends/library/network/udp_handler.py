import socket
import socketserver

from frontends.library.abstractions.connections import (
    NetworkServiceBase,
    ServerParams,
    UdpConnectionBase,
    WorkerMixin,
)

from .datagram import send_datagram


class UdpConnection(UdpConnectionBase):
    def send(self, data: object) -> None:
        if not isinstance(data, bytes):
            raise TypeError("UDP requires a byte buffer")
        conn: socket.socket = self.handler.request[1]
        send_datagram(conn, data, self.handler.client_address)


class UdpHandler(socketserver.BaseRequestHandler):
    request: tuple[bytes, socket.socket]
    conn: UdpConnection

    def handle(self) -> None:
        data = self.request[0]
        if not data:
            return
        assert isinstance(self.server, _ThreadingUDPServer)
        self.conn = UdpConnection(self, self.server.unispy_param)
        self.conn.on_received(data)

    def send(self, data: bytes) -> None:
        conn: socket.socket = self.request[1]
        send_datagram(conn, data, self.client_address)


class _ThreadingUDPServer(WorkerMixin, socketserver.ThreadingUDPServer):
    unispy_param: ServerParams

    def __init__(self, unispy_param: ServerParams, RequestHandlerClass) -> None:
        self.unispy_param = unispy_param
        server_address = (
            self.unispy_param.config.listening_address,
            self.unispy_param.config.listening_port,
        )
        self.allow_reuse_address = True
        super().__init__(server_address, RequestHandlerClass)


class FullDatagramServer(_ThreadingUDPServer):
    """Receive a full IPv4 UDP payload before protocol-specific size checks."""

    max_packet_size = 65535


class UdpService(NetworkServiceBase):
    server_cls: type[_ThreadingUDPServer] = _ThreadingUDPServer
    handler_cls: type[socketserver.BaseRequestHandler] = UdpHandler

    def __init__(self, param: ServerParams) -> None:
        super().__init__(param)
        self._server = self.server_cls(param, self.handler_cls)

    def __exit__(self, *args):
        self._server.__exit__(*args)
