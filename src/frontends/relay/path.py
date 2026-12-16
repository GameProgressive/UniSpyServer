"""Optional encrypted IPv4 peer path. QUIC controls pairing and fallback."""

import logging
import secrets
import socket
import struct
import time

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from frontends.relay.wire import FRAGMENT, GAME

PREFIX = b"\x00USP"
HEAD = struct.Struct("!4sIBQ")
PROBE, ACK = 8, 9


class PeerPath:
    def __init__(self, role, offer):
        self.role = role
        self.offer = offer
        self.addr = (socket.inet_ntoa(offer[:4]), int.from_bytes(offer[4:6], "big"))
        self.tx = AESGCM(offer[6:38])
        self.rx = AESGCM(offer[38:])
        self.seq = 0
        self.high = -1
        self.seen = set()
        self.challenge = None
        self.valid_until = 0
        self.next_probe = 0

    def active(self):
        return time.monotonic() < self.valid_until

    def packet(self, kind, payload):
        self.seq += 1
        head = HEAD.pack(PREFIX, *self.role, self.seq)
        nonce = secrets.token_bytes(12)
        return head + nonce + self.tx.encrypt(nonce, bytes([kind]) + payload, head)

    def probe(self, transport):
        now = time.monotonic()
        if now >= self.next_probe:
            self.challenge = secrets.token_bytes(12)
            self.next_probe = now + (1 if self.active() else 0.25)
            transport.sendto(self.packet(PROBE, self.challenge), self.addr)

    def accept(self, data, addr, transport, deliver):
        if addr[:2] != self.addr or not HEAD.size + 29 <= len(data) <= 1200:
            return
        prefix, cookie, index, seq = HEAD.unpack_from(data)
        if prefix != PREFIX or (cookie, 1 - index) != self.role:
            return
        if seq in self.seen or seq <= self.high - 256:
            return
        try:
            plain = self.rx.decrypt(
                data[HEAD.size : HEAD.size + 12],
                data[HEAD.size + 12 :],
                data[: HEAD.size],
            )
        except InvalidTag:
            return
        self.high = max(self.high, seq)
        self.seen.add(seq)
        if len(self.seen) > 256:
            self.seen = {n for n in self.seen if n > self.high - 256}
        kind, payload = plain[0], plain[1:]
        if kind == PROBE and len(payload) == 12:
            transport.sendto(self.packet(ACK, payload), self.addr)
        elif (
            kind == ACK
            and self.challenge is not None
            and secrets.compare_digest(payload, self.challenge)
        ):
            if not self.active():
                logging.info("Encrypted peer path active")
            self.challenge = None
            self.valid_until = time.monotonic() + 3
        elif kind in (GAME, FRAGMENT):
            deliver(kind, payload)
