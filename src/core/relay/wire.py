"""UniSpy relay v1. Each frame is one QUIC DATAGRAM, never a stream."""

import asyncio
import struct
import time
from pathlib import Path

from aioquic.asyncio import QuicConnectionProtocol
from aioquic.quic.configuration import QuicConfiguration
from aioquic.quic.events import DatagramFrameReceived, HandshakeCompleted

ALPN = "unispy-relay/1"
MAGIC = bytes.fromhex("fdfc1e666ab2")
HELLO, READY, NAT, GAME, FRAGMENT = range(5)
AUTO, PATH, AVAILABLE = range(5, 8)
HEADER = struct.Struct("!BIB")  # kind, NATNEG cookie, client index
MAX_PAYLOAD = 1100  # stays below the 1200-byte QUIC path minimum
IDLE = 120


def configuration(client):
    return QuicConfiguration(
        is_client=client,
        alpn_protocols=[ALPN],
        max_datagram_frame_size=1200,
        idle_timeout=35,
    )


def read_key(path):
    key = bytes.fromhex(Path(path).read_text().strip())
    if len(key) != 32:
        raise ValueError("Expected a 32-byte hex relay key")
    return key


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


class Tunnel(QuicConnectionProtocol):
    established = False

    def send(self, kind, role, payload):
        if not self.established or len(payload) > MAX_PAYLOAD:
            return
        frame = HEADER.pack(kind, *role) + payload
        if len(frame) > (self._quic.get_datagram_frame_capacity() or 0):
            return
        # aioquic 1.9 queues DATAGRAMs without a limit. Drop under congestion.
        if len(self._quic._datagrams_pending) >= 256:
            return
        self._quic.send_datagram_frame(frame)
        self.transmit()

    def quic_event_received(self, event):
        if isinstance(event, HandshakeCompleted):
            self.established = event.alpn_protocol == ALPN
        elif isinstance(event, DatagramFrameReceived) and self.established:
            if HEADER.size <= len(event.data) <= HEADER.size + MAX_PAYLOAD:
                kind, cookie, index = HEADER.unpack_from(event.data)
                if index < 2:
                    self.receive(kind, (cookie, index), event.data[HEADER.size :])

    def receive(self, kind, role, payload):
        raise NotImplementedError


async def expire(entries):
    while True:
        await asyncio.sleep(5)
        now = asyncio.get_running_loop().time()
        for role, entry in list(entries.items()):
            if now - entry.last > IDLE:
                entries.pop(role).close()


# Only the two local adapters fragment/reassemble. Relay nodes never wait for
# missing fragments, and a lost datagram cannot block the next message.
PART = struct.Struct("!IBB")
CHUNK = 1024


def fragments(sequence, payload):
    if len(payload) <= MAX_PAYLOAD:
        yield GAME, payload
    elif len(payload) <= 65507:
        count = (len(payload) + CHUNK - 1) // CHUNK
        for i in range(count):
            yield (
                FRAGMENT,
                PART.pack(sequence, i, count) + payload[i * CHUNK : (i + 1) * CHUNK],
            )


class Reassembly:
    def __init__(self):
        self.pending = {}

    def add(self, packet):
        if len(packet) <= PART.size:
            return None
        seq, index, count = PART.unpack_from(packet)
        data = packet[PART.size :]
        if not (2 <= count <= 64 and index < count and len(data) <= CHUNK):
            return None
        if index < count - 1 and len(data) != CHUNK:
            return None
        now = time.monotonic()
        for key, (deadline, _) in list(self.pending.items()):
            if deadline <= now:
                del self.pending[key]
        if seq not in self.pending:
            if len(self.pending) >= 16:
                self.pending.pop(next(iter(self.pending)))
            self.pending[seq] = now + 0.5, [None] * count
        parts = self.pending[seq][1]
        if len(parts) != count:
            return None
        parts[index] = data
        if None not in parts:
            del self.pending[seq]
            result = b"".join(parts)
            if len(result) <= 65507:
                return result
        return None
