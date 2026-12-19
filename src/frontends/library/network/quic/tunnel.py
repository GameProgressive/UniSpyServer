"""Bounded QUIC datagram transport. Subclasses supply their own codec."""

import logging

from aioquic.asyncio.protocol import QuicConnectionProtocol
from aioquic.quic.events import DatagramFrameReceived, HandshakeCompleted

from core.listener import format_event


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
        logging.getLogger("unispy").info(
            format_event("send", repr(frame), prefix=f"[{self.alpn}]")
        )
        self._quic.send_datagram_frame(frame)
        self.transmit()

    def quic_event_received(self, event):
        if isinstance(event, HandshakeCompleted):
            self.established = event.alpn_protocol == self.alpn
        elif isinstance(event, DatagramFrameReceived) and self.established:
            logging.getLogger("unispy").info(
                format_event("recv", repr(event.data), prefix=f"[{self.alpn}]")
            )
            self.receive_frame(event.data)

    def receive_frame(self, frame: bytes) -> None:
        raise NotImplementedError
