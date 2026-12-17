"""One reader per stream, serialized writes, and process-local peer routing."""

import socketserver
from contextlib import suppress
from time import monotonic
from uuid import uuid4

from core.contracts.electronic_arts.blaze_redirector import frame_size
from core.contracts.gateway import Request, Response
from core.contracts.listeners import ENDPOINTS, Endpoint

from ..transport.gateway import GatewayClient
from ..transport.peers import Channel as Channel
from ..transport.peers import Peers as Peers
from ..transport.peers import Stream
from .datagram import MAX_PAYLOAD
from .parameters import listener_params
from .tcp_handler import TcpConnection, _ThreadingTcpServer
from .udp_handler import UdpConnection, _ThreadingUDPServer


def packet_size(endpoint: Endpoint, buffer: bytearray) -> int | None:
    size = None
    if endpoint.transport == "ea" and len(buffer) >= 12:
        size = int.from_bytes(buffer[8:12], "big")
        if size < 12 or not buffer[:4].isalnum():
            raise ValueError("Invalid EA packet")
    elif endpoint.transport == "medius" and len(buffer) >= 3:
        length = int.from_bytes(buffer[1:3], "little")
        if length > 8192:
            raise ValueError("Oversized Medius payload")
        size = 3 + length + (4 if buffer[0] & 128 else 0)
    elif endpoint.transport == "np" and len(buffer) >= 5:
        size = int.from_bytes(buffer[3:5], "little")
        if size < 13:
            raise ValueError("Invalid NP length")
    elif endpoint.transport == "blaze":
        size = frame_size(buffer)
    if size is not None and size > endpoint.limit:
        raise ValueError("Oversized frame")
    return size


class SocketClient(GatewayClient):
    def serve(self, stream: Stream, template: Request, peers: Peers):
        self.spec = spec = ENDPOINTS[self.server_config.server_name]
        self.template = template
        self.channel = Channel(stream)
        self.peers = peers
        self.codecs = peers.codecs
        key = template.connection_id
        self.peers.track(spec.family, key, self.channel)
        try:
            self.on_connected()
            self._run(stream)
        except (OSError, ValueError, EOFError):
            pass
        finally:
            self.peers.track(spec.family, key, None)
            try:
                if not self.disconnect_sent and spec.transport not in (
                    "ladder",
                    "blaze",
                ):
                    self._process("CLOSE")
            finally:
                peers.codecs.pop((spec.module, key), None)
                self.on_disconnected()

    def datagram(self, data: bytes, host: str, port: int, peers: Peers):
        spec = ENDPOINTS[self.server_config.server_name]
        response = self.exchange(
            Request(
                method="UDP",
                path=spec.path,
                client_ip=self.connection.remote_ip,
                client_port=self.connection.remote_port,
                server_ip=host,
                server_port=port,
                body=data,
            )
        )
        if response.status == 200:
            if response.body and len(response.body) <= MAX_PAYLOAD:
                with suppress(OSError):
                    self.connection.send(response.body)
            peers.deliver_all(spec, host, response.deliveries)

    def _process(self, method: str, body: bytes = b"") -> bool:
        message = self.template.model_copy(update={"method": method, "body": body})
        response: Response = self.exchange(message)
        if response.status >= 400:
            return False
        if response.body and method != "CLOSE":
            self.channel.send(response.body)
        self.peers.deliver_all(self.spec, message.server_ip, response.deliveries)
        return not response.close

    def _run(self, stream: Stream):
        spec = self.spec
        ladder = spec.transport == "ladder"
        if not ladder and spec.transport != "blaze" and not self._process("OPEN"):
            return
        buffer = bytearray()
        heartbeat = spec.transport in ("ea", "np")
        tick = monotonic() + 30
        deadline = monotonic() + (10 if ladder else 300)
        while (now := monotonic()) < deadline:
            if heartbeat and now >= tick:
                if not self._process("TICK"):
                    return
                tick = now + 30
            stream.settimeout(
                max(0.001, min(deadline, tick if heartbeat else deadline) - now)
            )
            try:
                data = stream.recv(16384)
            except TimeoutError:
                continue
            if not data:
                if ladder and buffer:
                    self._process("TCP", bytes(buffer))
                return
            buffer.extend(data)
            if ladder:
                if len(buffer) > spec.limit:
                    return
                continue
            while (size := packet_size(spec, buffer)) is not None and len(
                buffer
            ) >= size:
                frame = bytes(buffer[:size])
                del buffer[:size]
                if not self._process("TCP", frame):
                    return
                deadline = monotonic() + 300
            if len(buffer) > spec.limit:
                return


class Datagram(socketserver.BaseRequestHandler):
    def handle(self):
        assert isinstance(self.server, _ThreadingUDPServer)
        params = listener_params(self.server.unispy_param)
        data, sock = self.request
        spec = ENDPOINTS[params.config.server_name]
        host, port = sock.getsockname()[:2]
        ip = self.client_address[0]
        if not data or len(data) > spec.limit or not params.rate.accept(ip):
            return
        conn = UdpConnection(self, params)
        client = conn._client
        assert isinstance(client, SocketClient)
        client.datagram(data, host, port, params.peers)


class Connection(socketserver.BaseRequestHandler):
    def handle(self):
        assert isinstance(self.server, _ThreadingTcpServer)
        params = listener_params(self.server.unispy_param)
        ip, port = self.client_address[:2]
        if not params.rate.accept(ip):
            return
        spec = ENDPOINTS[params.config.server_name]
        host, local_port = self.request.getsockname()[:2]
        key = uuid4().hex
        template = Request(
            method="OPEN",
            path=spec.path,
            client_ip=ip,
            client_port=port,
            server_ip=host,
            server_port=local_port,
            connection_id=key,
        )
        try:
            stream: Stream = (
                params.tls.accept(self.request)[0] if params.tls else self.request
            )
        except (OSError, ValueError):
            return
        try:
            conn = TcpConnection(self, params)
            client = conn._client
            assert isinstance(client, SocketClient)
            client.serve(stream, template, params.peers)
        finally:
            if params.tls:
                stream.close()
