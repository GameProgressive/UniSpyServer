import frontends.gamespy.protocols.quic_relay.contracts.wire as wire
from frontends.library.network.quic.fragmentation import MAX_PAYLOAD
from frontends.library.network.quic.tunnel import DatagramTunnel

from ..contracts.requests import parse
from ..contracts.responses import encode


class Tunnel(DatagramTunnel):
    alpn = wire.ALPN

    def send(self, kind, role, payload):
        if self.established and len(payload) <= MAX_PAYLOAD:
            self.send_frame(encode(kind, role, payload))

    def receive_frame(self, frame: bytes) -> None:
        request = parse(frame)
        if request is not None:
            self.receive(*request)

    def receive(self, kind, role, payload):
        raise NotImplementedError
