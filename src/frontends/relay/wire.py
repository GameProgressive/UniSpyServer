"""GameSpy relay v1 datagram codec."""

import struct

from frontends.library.network.quic.fragmentation import MAX_PAYLOAD
from frontends.library.network.quic.fragmentation import fragments as split
from frontends.library.network.quic.tunnel import DatagramTunnel

ALPN = "unispy-relay/1"
MAGIC = bytes.fromhex("fdfc1e666ab2")
HELLO, READY, NAT, GAME, FRAGMENT = range(5)
AUTO, PATH, AVAILABLE = range(5, 8)
HEADER = struct.Struct("!BIB")  # kind, NATNEG cookie, client index


def nat_role(packet):
    if len(packet) < 14 or not packet.startswith(MAGIC):
        return None
    kind = packet[7]
    if kind == 0 and (len(packet) < 21 or packet[12] > 3):
        return None
    if kind not in (0, 3, 6, 13):
        return None
    index = packet[13]
    if index in (0, 1):
        return int.from_bytes(packet[8:12], "big"), index
    return None


class Tunnel(DatagramTunnel):
    alpn = ALPN

    def send(self, kind, role, payload):
        if not self.established or len(payload) > MAX_PAYLOAD:
            return
        frame = HEADER.pack(kind, *role) + payload
        self.send_frame(frame)

    def receive_frame(self, frame: bytes) -> None:
        if HEADER.size <= len(frame) <= HEADER.size + MAX_PAYLOAD:
            kind, cookie, index = HEADER.unpack_from(frame)
            if index < 2:
                self.receive(kind, (cookie, index), frame[HEADER.size :])

    def receive(self, kind, role, payload):
        raise NotImplementedError


def fragments(sequence, payload):
    yield from split(sequence, payload, GAME, FRAGMENT)
