from core.framing import FrameBuffer
import socket
import socketserver

from frontends.gamespy.library.abstractions.client import ClientBase
from frontends.gamespy.library.abstractions.connections import (
    ConnectionBase,
    NetworkServiceBase,
    WorkerMixin,
    ServerParams,
)
from frontends.gamespy.library.configs import CONFIG
from frontends.gamespy.library.network import DATA_SIZE


class TcpConnection(ConnectionBase):
    def on_received(self, data: bytes) -> None:
        if self.unispy_param.config.server_name != "Chat":
            for frame in self.frames.feed(data):
                self._client.on_received(frame)
            return

        # CRYPT can enable stream encryption midway through a TCP read.
        while data:
            if self._client.crypto is not None:
                plain = self._client.crypto.decrypt(data)
                data = b""
            else:
                line, end, data = data.partition(b"\n")
                plain = line + end
            for frame in self.frames.feed(plain):
                self._client.dispatch_frame(frame)

    def send(self, data: bytes) -> None:
        assert isinstance(data, bytes)
        sock: socket.socket = self.handler.request
        sock.sendall(data)

    def on_connected(self) -> None:
        name = self.unispy_param.config.server_name
        if name == "ServerBrowserV2":
            self.frames = FrameBuffer()
        elif name == "Chat":
            self.frames = FrameBuffer(b"\n", limit=65536)
        else:
            self.frames = FrameBuffer(b"\\final\\")
        self._client.on_connected()

    def on_disconnected(self) -> None:
        self._client.on_disconnected()

    def disconnect(self) -> None:
        sock: socket.socket = self.handler.request
        sock.close()


class TcpHandler(socketserver.BaseRequestHandler):
    request: socket.socket
    conn: TcpConnection

    def handle(self) -> None:
        self.conn = TcpConnection(
            self, self.server.unispy_param)  # type: ignore
        try:
            self.conn.on_connected()
            while True:
                data = self.request.recv(DATA_SIZE)
                # ignore disconnect data
                if not data:
                    break
                self.conn.on_received(data)
        except (ConnectionResetError, TimeoutError):
            pass
        except Exception as e:
            if str(e):
                self.conn.unispy_param.logger.error(e)  # type: ignore
            else:
                self.conn.unispy_param.logger.error(
                    type(e).__name__)  # type: ignore
        finally:
            self.conn.on_disconnected()


class _ThreadingTcpServer(WorkerMixin, socketserver.ThreadingTCPServer):
    unispy_param: ServerParams
    connection_pool: dict[str, TcpHandler]
    def __init__(self, unispy_param: ServerParams,
                 RequestHandlerClass) -> None:
        self.unispy_param = unispy_param
        server_address = (self.unispy_param.config.listening_address,
                          self.unispy_param.config.listening_port)
        super().__init__(server_address, RequestHandlerClass, bind_and_activate=False)
        self.allow_reuse_address = True


class TcpService(NetworkServiceBase):

    def __init__(self, param: ServerParams) -> None:
        super().__init__(param)
        self._server = _ThreadingTcpServer(
            param,
            TcpHandler
        )
        self._server.server_bind()
        self._server.server_activate()


class TestClient(ClientBase):
    def _create_switcher(self, buffer) -> None:
        # return super().create_switcher(buffer)
        print(buffer)
        pass

    def on_connected(self) -> None:
        # return super().on_connected()
        print("connected!")
        pass


if __name__ == "__main__":
    from frontends.tests.gamespy.library.mock_objects import LogMock

    s_param = ServerParams(list(CONFIG.servers.values())
                           [0], TestClient, LogMock())
    s = TcpService(s_param)
    s.start()
    pass
