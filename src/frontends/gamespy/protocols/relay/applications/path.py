"""A standard QUIC connection per authorized game, sharing the relay UDP socket."""

import hashlib
import hmac
import logging
import secrets
import socket
import ssl
import time
from datetime import UTC, datetime, timedelta

from aioquic._buffer import Buffer
from aioquic.quic.connection import QuicConnection
from aioquic.quic.events import (
    ConnectionTerminated,
    DatagramFrameReceived,
    HandshakeCompleted,
)
from aioquic.quic.packet import QuicPacketType, pull_quic_header
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

import core.contracts.gamespy.relay.wire as wire
from frontends.library.network.quic.connection import configuration
from frontends.library.network.quic.fragmentation import MAX_PAYLOAD

NAME = "peer.unispy.invalid"
ALPN = "unispy-peer/1"


class Identity:
    """The private key stays on the accepting frontend."""

    def __init__(self):
        self.key = ec.generate_private_key(ec.SECP256R1())
        now = datetime.now(UTC)
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, NAME)])
        self.cert = (
            x509.CertificateBuilder()
            .subject_name(name)
            .issuer_name(name)
            .public_key(self.key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=5))
            .not_valid_after(now + timedelta(days=7))
            .add_extension(
                x509.SubjectAlternativeName([x509.DNSName(NAME)]), critical=False
            )
            .sign(self.key, hashes.SHA256())
        )
        self.der = self.cert.public_bytes(serialization.Encoding.DER)


class PeerPath:
    def __init__(self, role, offer, identity: Identity):
        self.role = role
        self.offer = offer
        self.addr = (socket.inet_ntoa(offer[:4]), int.from_bytes(offer[4:6], "big"))
        self.grant = offer[6:38]
        self.token = hashlib.sha256(self.grant).digest()[:16]
        self.client = role[1] == 0
        self.config = configuration(self.client, ALPN)
        self.config.idle_timeout = 6
        if self.client:
            cert = x509.load_der_x509_certificate(offer[38:])
            self.config.cadata = cert.public_bytes(serialization.Encoding.PEM)
            self.config.server_name = NAME
            self.config.verify_mode = ssl.CERT_REQUIRED
            self.config.token = self.token
        else:
            self.config.certificate = identity.cert
            self.config.private_key = identity.key
        self.connection: QuicConnection | None = None
        self.renew()
        self.reset()

    def renew(self):
        self.lease = time.monotonic() + 25

    def reset(self):
        self.connection = None
        self.established = False
        self.received_game = False
        self.valid_until = 0.0
        self.next_probe = 0.0
        self.challenge = None
        self.initial = None
        self.started = 0.0

    def active(self):
        return time.monotonic() < min(self.valid_until, self.lease)

    def _flush(self, transport, now):
        if self.connection:
            for data, addr in self.connection.datagrams_to_send(now):
                transport.sendto(data, addr)

    def send(self, transport, kind, payload):
        if kind in (wire.GAME, wire.FRAGMENT) and not self.active():
            return False
        conn = self.connection
        if not self.established or conn is None or len(payload) > MAX_PAYLOAD:
            return False
        if len(conn._datagrams_pending) >= 256 or len(payload) + 1 > (
            conn.get_datagram_frame_capacity() or 0
        ):
            return False
        conn.send_datagram_frame(bytes([kind]) + payload)
        self._flush(transport, time.monotonic())
        return True

    def probe(self, transport):
        now = time.monotonic()
        if now >= self.lease:
            self.reset()
            return
        if self.connection:
            deadline = self.connection.get_timer()
            if deadline is not None and deadline <= now:
                self.connection.handle_timer(now)
                self._events(transport, None, now)
            if now > max(self.started + 7, self.valid_until + 2):
                self.reset()
        if self.connection is None and self.client:
            self.connection = QuicConnection(configuration=self.config)
            self.connection.connect(self.addr, now)
            self.started = now
        if now >= self.next_probe:
            self.next_probe = now + (1 if self.active() else 0.25)
            if self.established:
                self.challenge = secrets.token_bytes(16)
                self.send(transport, wire.PROBE, self.challenge)
            elif not self.client:
                # Open the reverse NAT mapping. No credentials or game data.
                transport.sendto(bytes(1), self.addr)
        self._flush(transport, now)

    def accept(self, data, addr, transport, deliver):
        now = time.monotonic()
        if addr[:2] != self.addr or now >= self.lease or len(data) < 8:
            return False
        try:
            header = pull_quic_header(Buffer(data=data), host_cid_length=8)
        except ValueError:
            return False
        if not self.client and header.packet_type == QuicPacketType.INITIAL:
            if (
                len(data) < 1200
                or header.token != self.token
                or header.version not in self.config.supported_versions
            ):
                return False
            if self.connection is None:
                self.initial = header.destination_cid
                self.connection = QuicConnection(
                    configuration=self.config,
                    original_destination_connection_id=self.initial,
                )
                self.started = now
        conn = self.connection
        if conn is None or (
            header.destination_cid != self.initial
            and not any(cid.cid == header.destination_cid for cid in conn._host_cids)
        ):
            return False
        conn.receive_datagram(data, self.addr, now)
        self._events(transport, deliver, now)
        self._flush(transport, now)
        return True

    def _events(self, transport, deliver, now):
        conn = self.connection
        if conn is None:
            return
        while (event := conn.next_event()) is not None:
            if isinstance(event, ConnectionTerminated):
                self.reset()
                return
            if isinstance(event, HandshakeCompleted):
                self.established = event.alpn_protocol == ALPN
                if self.client and (
                    not event.peer_certificates
                    or event.peer_certificates[0].public_bytes(
                        serialization.Encoding.DER
                    )
                    != self.offer[38:]
                ):
                    self.reset()
                    return
                self.next_probe = 0
            if (
                not self.established
                or not isinstance(event, DatagramFrameReceived)
                or not event.data
            ):
                continue
            kind, payload = event.data[0], event.data[1:]
            if kind == wire.PROBE and len(payload) == 16:
                proof = hmac.digest(
                    self.grant, bytes([self.role[1]]) + payload, "sha256"
                )
                self.send(transport, wire.ACK, proof)
            elif kind == wire.ACK and self.challenge is not None:
                expected = hmac.digest(
                    self.grant, bytes([1 - self.role[1]]) + self.challenge, "sha256"
                )
                if hmac.compare_digest(expected, payload):
                    if not self.active():
                        logging.info("QUIC peer path active")
                    self.valid_until = now + 3
                    self.challenge = None
            elif (
                kind in (wire.GAME, wire.FRAGMENT)
                and self.active()
                and deliver
                and len(payload) <= MAX_PAYLOAD
            ):
                if not self.received_game:
                    self.received_game = True
                    logging.info("QUIC peer gameplay received")
                deliver(kind, payload)
