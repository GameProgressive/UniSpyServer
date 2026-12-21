"""GameSpy framing adapters over the common TCP transport."""

from frontends.library.network.framing import FrameBuffer
from frontends.library.network.tcp_handler import TcpConnection as BaseConnection
from frontends.library.network.tcp_handler import TcpHandler as BaseHandler
from frontends.library.network.tcp_handler import TcpService as BaseService


class TcpConnection(BaseConnection):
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

    def on_connected(self) -> None:
        name = self.unispy_param.config.server_name
        if name == "ServerBrowserV2":
            self.frames = FrameBuffer()
        elif name == "Chat":
            self.frames = FrameBuffer(b"\n", limit=65536)
        else:
            self.frames = FrameBuffer(b"\\final\\")
        super().on_connected()


class TcpHandler(BaseHandler):
    connection_cls = TcpConnection


class TcpService(BaseService):
    handler_cls = TcpHandler
