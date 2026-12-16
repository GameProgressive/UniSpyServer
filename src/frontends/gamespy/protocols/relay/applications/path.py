import logging
import secrets
import socket
import time

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

import core.contracts.gamespy.relay.wire as wire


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
        head = wire.HEAD.pack(wire.PREFIX, *self.role, self.seq)
        nonce = secrets.token_bytes(12)
        return head + nonce + self.tx.encrypt(nonce, bytes([kind]) + payload, head)

    def probe(self, transport):
        now = time.monotonic()
        if now >= self.next_probe:
            self.challenge = secrets.token_bytes(12)
            self.next_probe = now + (1 if self.active() else 0.25)
            transport.sendto(self.packet(wire.PROBE, self.challenge), self.addr)

    def accept(self, data, addr, transport, deliver):
        if addr[:2] != self.addr or not wire.HEAD.size + 29 <= len(data) <= 1200:
            return
        prefix, cookie, index, seq = wire.HEAD.unpack_from(data)
        if prefix != wire.PREFIX or (cookie, 1 - index) != self.role:
            return
        if seq in self.seen or seq <= self.high - 256:
            return
        try:
            plain = self.rx.decrypt(
                data[wire.HEAD.size : wire.HEAD.size + 12],
                data[wire.HEAD.size + 12 :],
                data[: wire.HEAD.size],
            )
        except InvalidTag:
            return
        self.high = max(self.high, seq)
        self.seen.add(seq)
        if len(self.seen) > 256:
            self.seen = {n for n in self.seen if n > self.high - 256}
        kind, payload = plain[0], plain[1:]
        if kind == wire.PROBE and len(payload) == 12:
            transport.sendto(self.packet(wire.ACK, payload), self.addr)
        elif (
            kind == wire.ACK
            and self.challenge is not None
            and secrets.compare_digest(payload, self.challenge)
        ):
            if not self.active():
                logging.info("Encrypted peer path active")
            self.challenge = None
            self.valid_until = time.monotonic() + 3
        elif kind in (wire.GAME, wire.FRAGMENT):
            deliver(kind, payload)
