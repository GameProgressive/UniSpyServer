"""Socket-level console handshakes with a disposable RSA identity."""

import hmac
import os
import socket
import ssl
import unittest
import warnings
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from frontends.library.network.tls import legacy
from frontends.library.network.tls.legacy_hello import SSL3, TLS10
from frontends.library.network.tls.legacy_records import (
    ALERT,
    APPLICATION,
    HANDSHAKE,
    MAX_PLAIN,
    RecordCipher,
    finished,
    keys,
    message,
    record,
)


def _vector(data: bytes) -> bytes:
    return len(data).to_bytes(2) + data


def _hello(version: bytes, suites: bytes, extensions: bytes = b"") -> bytes:
    body = version + bytes(range(32)) + b"\x00" + _vector(suites) + b"\x01\x00"
    return message(1, body + (_vector(extensions) if extensions else b""))


def _read(sock: socket.socket, count: int) -> bytes:
    out = bytearray()
    while len(out) < count:
        chunk = sock.recv(count - len(out))
        if not chunk:
            raise ConnectionError("truncated reply")
        out.extend(chunk)
    return bytes(out)


def _frame(sock: socket.socket, kind: int) -> bytes:
    head = _read(sock, 5)
    if head[0] != kind:
        raise AssertionError(head)
    return _read(sock, int.from_bytes(head[3:]))


class HelloTests(unittest.TestCase):
    def classify(self, wire: bytes):
        client, server = socket.socketpair()
        with client, server:
            client.sendall(wire)
            result = legacy.peek_hello(server, 0.5)
            self.assertEqual(_read(server, len(wire)), wire)
            return result

    def test_console_and_modern_fingerprints(self):
        names = b"\x00" + _vector(b"WfC.Example.org")
        sni = b"\0\0" + _vector(_vector(names))
        for version, suites, extensions, path, chosen in (
            (SSL3, b"\0\4", b"", "gamespy_sdk", 4),
            (SSL3, b"\0\4\0\5", b"", "ntr_nitro", 5),
            (TLS10, b"\0\5", b"", "twl_dsi", 5),
            (TLS10, b"\0\x35\0\x2f", sni, "rvl_wii", 53),
            (b"\3\3", b"\xc0\x2f\0\x35", sni, "modern", 0),
            (b"\3\3", b"\0\x35", sni + b"\0\x2b\0\3\2\3\4", "modern", 0),
        ):
            with self.subTest(path=path):
                wire = b"".join(
                    record(HANDSHAKE, TLS10, bytes([c]))
                    for c in _hello(version, suites, extensions)
                )
                hello = self.classify(wire)
                self.assertEqual((hello.path, hello.suite), (path, chosen))
                self.assertEqual(hello.sni, "wfc.example.org" if extensions else None)

    def test_dnas_compatible_framing(self):
        specs = b"\0\0\x66\0\0\5\0\0\4\7\0\xc0"
        body = b"\1\3\1\0\x0c\0\0\0\x10" + specs + b"n" * 16
        hello = self.classify((len(body) | 0x8000).to_bytes(2) + body)
        self.assertEqual(hello.path, "sce_dnas")
        self.assertEqual(hello.suite, 4)
        self.assertEqual(hello.random, b"\0" * 16 + b"n" * 16)
        self.assertEqual(hello.transcript, body)

    def test_bad_hello_and_timeout(self):
        for wire in (
            b"\x16\x03\x00\0\0",
            b"\x16\x03\x01\x10\x01",
            record(HANDSHAKE, TLS10, _hello(TLS10, b"\x04")),
            record(HANDSHAKE, TLS10, _hello(TLS10, b"\0\4", b"\0\0\0\0")),
            record(HANDSHAKE, TLS10, _hello(TLS10, b"\0\4") + b"\0"),
        ):
            with self.assertRaises(OSError):
                self.classify(wire)
        client, server = socket.socketpair()
        with client, server:
            client.sendall(b"\x16")
            with self.assertRaises(TimeoutError):
                legacy.peek_hello(server, 0.03)
            self.assertIsNone(server.gettimeout())


def console_client(
    sock: socket.socket,
    identity: legacy.Identity,
    *,
    version: bytes = TLS10,
    suite: int = 4,
    dnas: bool = False,
    invalid: bool = False,
) -> legacy.LegacySocket:
    """Test client with a pinned console certificate and a checked server Finished."""
    if dnas:
        specs = b"\0\0\x66\0\0\5\0\0\4\7\0\xc0"
        hello = b"\1\3\1\0\x0c\0\0\0\x10" + specs + b"n" * 16
        random = b"\0" * 16 + b"n" * 16
        sock.sendall((len(hello) | 0x8000).to_bytes(2) + hello)
    else:
        hello = _hello(version, suite.to_bytes(2))
        random = hello[6:38]
        sock.sendall(record(HANDSHAKE, version, hello))
    flight = [_frame(sock, HANDSHAKE) for _ in range(3)]
    if flight[1] != identity.certificate or flight[2] != message(14, b""):
        raise AssertionError("Unexpected console certificate")
    pre = version + os.urandom(46)
    encrypted = identity.key.public_key().encrypt(pre, padding.PKCS1v15())
    exchange = message(16, encrypted if version == SSL3 else _vector(encrypted))
    transcript = hello + b"".join(flight) + exchange
    master, tx, rx = keys(version, suite, pre, random, flight[0][6:38], server=False)
    proof = finished(
        version, master, transcript + (b"X" if invalid else b""), server=False
    )
    sock.sendall(
        record(HANDSHAKE, version, exchange[:2])
        + record(HANDSHAKE, version, exchange[2:])
        + record(20, version, b"\x01")
        + tx.seal(HANDSHAKE, proof)
    )
    if _frame(sock, 20) != b"\x01" or rx.open(
        HANDSHAKE, _frame(sock, HANDSHAKE)
    ) != finished(version, master, transcript + proof, server=True):
        raise AssertionError("Invalid server Finished")
    return legacy.LegacySocket(sock, rx, tx)


class LegacyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(cls.enterClassContext(TemporaryDirectory()))
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "localhost")])
        now = datetime.now(UTC)
        cert = (
            x509.CertificateBuilder()
            .subject_name(name)
            .issuer_name(name)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(hours=1))
            .not_valid_after(now + timedelta(hours=1))
            .add_extension(
                x509.SubjectAlternativeName([x509.DNSName("localhost")]), False
            )
            .sign(key, hashes.SHA256())
        )
        cls.cert_file = root / "leaf.pem"
        cls.cert_file.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        cls.key_file = root / "key.pem"
        cls.key_file.write_bytes(
            key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
        cls.identity = legacy.Identity.load(cls.cert_file, cls.key_file)

    def test_reject_wrong_certificate_key(self):
        other = self.key_file.with_name("other.pem")
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        other.write_bytes(
            key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
        with self.assertRaises(ValueError):
            legacy.Identity.load(self.cert_file, other)

    def echo(self, sock: socket.socket, payload: bytes) -> None:
        with sock:
            sock.settimeout(4)
            hello = legacy.peek_hello(sock, 2)
            stream = legacy.accept(sock, hello, self.identity, 3)
            self.assertEqual(stream.gettimeout(), 4)
            body = bytearray()
            while len(body) < len(payload):
                chunk = stream.recv(257)
                self.assertTrue(chunk)
                body.extend(chunk)
            self.assertEqual(bytes(body), payload)
            stream.sendall(bytes(body))
            stream.shutdown(socket.SHUT_WR)
            self.assertEqual(stream.recv(256), b"")

    def test_openssl_tls10_authenticated_aes_records(self):
        for cipher in ("AES128-SHA", "AES256-SHA"):
            with self.subTest(cipher=cipher):
                context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
                context.load_verify_locations(cafile=str(self.cert_file))
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", DeprecationWarning)
                    context.minimum_version = context.maximum_version = (
                        ssl.TLSVersion.TLSv1
                    )
                context.set_ciphers(cipher + ":@SECLEVEL=0")
                payload = os.urandom(MAX_PLAIN + 77)
                client, server = socket.socketpair()
                client.settimeout(4)
                with ThreadPoolExecutor(max_workers=1) as pool:
                    task = pool.submit(self.echo, server, payload)
                    try:
                        with context.wrap_socket(
                            client,
                            server_hostname="localhost",
                            suppress_ragged_eofs=False,
                        ) as stream:
                            self.assertEqual(stream.version(), "TLSv1")
                            stream.sendall(payload)
                            self.assertEqual(_read(stream, len(payload)), payload)
                            self.assertEqual(stream.recv(1), b"")
                            stream.unwrap().close()
                    finally:
                        task.result()

    def _console(self, version: bytes, suite: int, invalid: bool = False):
        payload = b"GET /test HTTP/1.0\r\n\r\n"
        client, server = socket.socketpair()
        client.settimeout(4)
        with ThreadPoolExecutor(max_workers=1) as pool, client:
            task = pool.submit(self.echo, server, payload)
            if invalid:
                with self.assertRaises(ConnectionError):
                    console_client(
                        client,
                        self.identity,
                        version=version,
                        suite=suite,
                        invalid=True,
                    )
                with self.assertRaisesRegex(OSError, "Invalid TLS Finished"):
                    task.result()
                return
            stream = console_client(client, self.identity, version=version, suite=suite)
            stream.sendall(payload)
            stream.shutdown(socket.SHUT_WR)
            self.assertEqual(stream.recv(4096), payload)
            self.assertEqual(stream.recv(1), b"")
            task.result()

    def test_rc4_console_handshakes(self):
        for version in (SSL3, TLS10):
            for suite in (4, 5):
                with self.subTest(version=version, suite=suite):
                    self._console(version, suite)

    def test_failed_finished_never_delivers_application_data(self):
        self._console(SSL3, 4, True)

    def test_premaster_rejection_is_indistinguishable_by_shape(self):
        key = self.identity.key
        secret = TLS10 + os.urandom(46)

        def encrypt(body: bytes) -> bytes:
            return key.public_key().encrypt(body, padding.PKCS1v15())

        self.assertEqual(legacy._premaster(key, encrypt(secret), TLS10), secret)
        for wire in (encrypt(secret[:-1]), encrypt(SSL3 + secret[2:]), bytes(256)):
            replacement = legacy._premaster(key, wire, TLS10)
            self.assertEqual(len(replacement), 48)
            self.assertNotEqual(replacement, legacy._premaster(key, wire, TLS10))

    def test_tls10_extended_padding_and_mac_boundaries(self):
        mac, key, iv = os.urandom(20), os.urandom(16), os.urandom(16)
        for padding_len in (1, 16, 33, 128, 256):
            data = bytes(MAX_PLAIN - ((MAX_PLAIN + 20 + padding_len) % 16))
            header = bytes(8) + record(APPLICATION, TLS10, data)
            tag = hmac.digest(mac, header, "sha1")
            padded = data + tag + bytes([padding_len - 1]) * padding_len
            for corrupt in (False, True):
                with self.subTest(padding=padding_len, corrupt=corrupt):
                    plain = bytearray(padded)
                    if corrupt:
                        plain[-padding_len] ^= 1
                    ciphertext = (
                        Cipher(algorithms.AES(key), modes.CBC(iv))
                        .encryptor()
                        .update(plain)
                    )
                    rx = RecordCipher(TLS10, mac, key, iv, encrypt=False)
                    if corrupt:
                        with self.assertRaises(OSError):
                            rx.open(APPLICATION, ciphertext)
                    else:
                        self.assertEqual(rx.open(APPLICATION, ciphertext), data)

    def test_authenticated_corruption_and_sequence_checks(self):
        for version, suite in ((SSL3, 4), (SSL3, 5), (TLS10, 47), (TLS10, 53)):
            with self.subTest(version=version, suite=suite):
                args = (version, suite, os.urandom(48), os.urandom(32), os.urandom(32))
                _, tx, _ = keys(*args, server=False)
                wire = tx.seal(APPLICATION, os.urandom(128))[5:]
                _, rx, _ = keys(*args)
                rx.open(APPLICATION, wire)
                with self.assertRaises(OSError):
                    rx.open(APPLICATION, wire)
                for index in (0, len(wire) - 1):
                    bad = bytearray(wire)
                    bad[index] ^= 1
                    _, rx, _ = keys(*args)
                    with self.assertRaises(OSError):
                        rx.open(APPLICATION, bytes(bad))

    def test_truncation_oversize_and_alert(self):
        for data in (b"", b"\x17\x03", b"\x17\x03\0\xff\xff", b"fatal"):
            _, rx, tx = keys(SSL3, 4, bytes(48), bytes(32), bytes(32))
            client, server = socket.socketpair()
            with client, server:
                stream = legacy.LegacySocket(server, rx, tx)
                if data == b"fatal":
                    _, sender, _ = keys(
                        SSL3, 4, bytes(48), bytes(32), bytes(32), server=False
                    )
                    data = sender.seal(ALERT, b"\x02\x28")
                client.sendall(data)
                client.shutdown(socket.SHUT_WR)
                with self.assertRaises(OSError):
                    stream.recv(10)
                with self.assertRaises(OSError):
                    tx.seal(APPLICATION, bytes(MAX_PLAIN + 1))
