"""Bounded QUIC datagram transport. Subclasses supply their own codec."""

from aioquic.asyncio.protocol import QuicConnectionProtocol
from aioquic.quic.events import DatagramFrameReceived, HandshakeCompleted


class DatagramTunnel(QuicConnectionProtocol):
    alpn: str
    established = False

    def send_frame(self, frame: bytes) -> None:
        if not self.established:
            return
        if len(frame) > (self._quic.get_datagram_frame_capacity() or 0):
            return
        # aioquic 1.9 queues DATAGRAMs without a limit. Drop under congestion.
        if len(self._quic._datagrams_pending) >= 256:
            return
        self._quic.send_datagram_frame(frame)
        self.transmit()

    def quic_event_received(self, event):
        if isinstance(event, HandshakeCompleted):
            self.established = event.alpn_protocol == self.alpn
        elif isinstance(event, DatagramFrameReceived) and self.established:
            self.receive_frame(event.data)

    def receive_frame(self, frame: bytes) -> None:
        raise NotImplementedError
