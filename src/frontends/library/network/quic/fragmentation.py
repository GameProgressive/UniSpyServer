"""Bounded UDP fragmentation and out-of-order reassembly."""

import struct
import time

MAX_PAYLOAD = 1100  # stays below the 1200-byte QUIC path minimum
PART = struct.Struct("!IBB")
CHUNK = 1024


def fragments(sequence, payload, whole, fragment):
    if len(payload) <= MAX_PAYLOAD:
        yield whole, payload
    elif len(payload) <= 65507:
        count = (len(payload) + CHUNK - 1) // CHUNK
        for i in range(count):
            yield (
                fragment,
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
