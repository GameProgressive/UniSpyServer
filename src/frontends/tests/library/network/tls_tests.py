"""Loopback TLS tests for shared HTTP and TCP transports."""

import logging
import socket
import socketserver
import ssl
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from core.contracts.listeners import ENDPOINTS
from core.listener import LogWriter, ServerConfig
from core.settings import runtime_options
from frontends.library.abstractions.connections import ServerParams
from frontends.library.network.http_handler import (
    HttpClient,
    HttpHandler,
    HttpsService,
)
from frontends.library.network.tcp_handler import SSLService
from frontends.library.network.tls.acceptor import TlsAcceptor
from frontends.library.network.tls.config import TlsConfig
from frontends.library.network.tls.legacy import Identity, LegacySocket

from .legacy_ssl_tests import console_client


def _identity(folder: Path, host: str, bits: int = 2048) -> tuple[Path, Path]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=bits)
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, host)])
    now = datetime.now(UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(days=1))
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName(host)]), critical=False
        )
        .sign(key, hashes.SHA256())
    )
    public = folder / (host + ".crt")
    private = folder / (host + ".key")
    public.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    private.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    return public, private


def _receive(sock: socket.socket | LegacySocket, length: int) -> bytes:
    result = bytearray()
    while len(result) < length:
        data = sock.recv(length - len(result))
        if not data:
            break
        result.extend(data)
    return bytes(result)


class TransportTlsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = Path(cls.enterClassContext(TemporaryDirectory()))
        cls.default = _identity(directory, "default.test")

    def setUp(self):
        self.pool = self.enterContext(ThreadPoolExecutor(max_workers=2))

    def test_console_only_identity(self):
        directory = Path(self.enterContext(TemporaryDirectory()))
        files = _identity(directory, "console.test", bits=1024)
        acceptor = TlsAcceptor(TlsConfig(default_identity=files, allow_legacy=True))
        left, right = socket.socketpair()
        with left, right:
            right.settimeout(3)
            future = self.pool.submit(acceptor.accept, left)
            client = console_client(right, Identity.load(*files))
            server = future.result(timeout=3)
            self.addCleanup(server.close)
            client.sendall(b"ping")
            self.assertEqual(server.recv(4), b"ping")

    def test_shared_listener_and_quic_identity(self):
        from frontends.gamespy.protocols.quic_relay.applications.path import (
            Identity as PeerIdentity,
        )
        from frontends.library.network.tls.identity import CERTIFICATE_PEM

        expected = ssl.PEM_cert_to_DER_cert(CERTIFICATE_PEM.decode("ascii"))
        self.assertEqual(PeerIdentity.der, expected)
        self.assertLessEqual(len(expected), 900)
        configs: list[TlsConfig] = []
        configs.extend(
            TlsConfig.shared(service)
            for service in ("BLAZE_REDIRECTOR", "FESL", "NP", "WEBSERVICES")
        )
        client = ssl.create_default_context(cadata=CERTIFICATE_PEM.decode("ascii"))
        for config in configs:
            acceptor = TlsAcceptor(config)
            left, right = socket.socketpair()
            with left, right:
                left.settimeout(3)
                right.settimeout(3)
                future = self.pool.submit(acceptor.accept, left)
                with client.wrap_socket(right, server_hostname="localhost") as conn:
                    server = future.result(timeout=3)
                    assert isinstance(server, ssl.SSLSocket)
                    with server:
                        self.assertEqual(conn.getpeercert(binary_form=True), expected)

    def test_protocol_tls_policy(self):
        from frontends.electronic_arts.protocols.blaze_redirector.applications.server_launcher import (
            Service as Blaze,
        )
        from frontends.electronic_arts.protocols.fesl.applications.server_launcher import (
            Service as Fesl,
        )
        from frontends.sony_computer_entertainment.protocols.np.applications.server_launcher import (
            Service as NP,
        )

        with patch.dict(runtime_options, {}, clear=True):
            self.assertIsNone(NP.tls_for(ENDPOINTS["NPUDP"]))
            self.assertIsNone(Fesl.tls_for(ENDPOINTS["FESL"]))
            for service, name in ((NP, "NP"), (Blaze, "BlazeRedirector")):
                self.assertIsInstance(service.tls_for(ENDPOINTS[name]), TlsAcceptor)
            runtime_options["UNISPY_FESL_TLS"] = "on"
            for name in ("FESL", "FESLServer"):
                self.assertIsInstance(Fesl.tls_for(ENDPOINTS[name]), TlsAcceptor)

    def test_direct_https(self):
        class Echo(HttpHandler):
            def do_POST(self):
                data = self.read_body(1024)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(data)

        config = ServerConfig(
            server_name="WebServices",
            server_id=uuid4(),
            listening_address="127.0.0.1",
            listening_port=0,
        )
        params = ServerParams(config, HttpClient, LogWriter(logging.getLogger()))
        tls = TlsAcceptor(TlsConfig(default_identity=self.default, allow_legacy=True))

        class Web(HttpsService):
            handler_cls = Echo

        server = self.enterContext(Web(params, tls=tls)._server)
        assert isinstance(server.server_address, tuple)
        for legacy in (False, True):
            with self.subTest(legacy=legacy):
                session = self.pool.submit(server.handle_request)
                raw = self.enterContext(
                    socket.create_connection(
                        ("127.0.0.1", server.server_address[1]), timeout=3
                    )
                )
                if legacy:
                    client = console_client(raw, Identity.load(*self.default))
                else:
                    context = ssl.create_default_context(cafile=self.default[0])
                    client = self.enterContext(
                        context.wrap_socket(raw, server_hostname="default.test")
                    )
                client.sendall(b"POST / HTTP/1.0\r\nContent-Length: 4\r\n\r\nping")
                response = b""
                while not response.endswith(b"\r\n\r\nping"):
                    block = client.recv(4096)
                    self.assertTrue(block)
                    response += block
                self.assertTrue(response.startswith(b"HTTP/1.0 200"))
                session.result(timeout=3)

    def test_direct_ssl_tcp(self):
        class Echo(socketserver.BaseRequestHandler):
            def handle(self):
                self.request.getsockname()
                self.request.sendall(self.request.recv(1024))

        class SecureEcho(SSLService):
            handler_cls = Echo

        config = ServerConfig(
            server_name="FESL",
            server_id=uuid4(),
            listening_address="127.0.0.1",
            listening_port=0,
        )
        params = ServerParams(config, HttpClient, LogWriter(logging.getLogger()))
        tls = TlsAcceptor(TlsConfig(default_identity=self.default, allow_legacy=True))
        server = self.enterContext(SecureEcho(params, tls=tls)._server)
        assert isinstance(server.server_address, tuple)
        for legacy in (False, True):
            with self.subTest(legacy=legacy):
                session = self.pool.submit(server.handle_request)
                raw = self.enterContext(
                    socket.create_connection(server.server_address, timeout=3)
                )
                if legacy:
                    client = console_client(raw, Identity.load(*self.default))
                else:
                    context = ssl.create_default_context(cafile=self.default[0])
                    client = self.enterContext(
                        context.wrap_socket(raw, server_hostname="default.test")
                    )
                client.sendall(b"ping")
                self.assertEqual(_receive(client, 4), b"ping")
                session.result(timeout=3)

    def test_secure_services_reject_plaintext(self):
        for service, name in ((HttpsService, "WebServices"), (SSLService, "FESL")):
            with self.subTest(name=name), patch.dict(runtime_options, {}, clear=True):
                config = ServerConfig(
                    server_name=name,
                    server_id=uuid4(),
                    listening_address="127.0.0.1",
                    listening_port=0,
                )
                params = ServerParams(
                    config, HttpClient, LogWriter(logging.getLogger())
                )
                server = self.enterContext(service(params)._server)
                assert isinstance(server.server_address, tuple)
                with patch.object(
                    server, "RequestHandlerClass", create=True
                ) as handler:
                    session = self.pool.submit(server.handle_request)
                    with socket.create_connection(
                        server.server_address, timeout=3
                    ) as raw:
                        raw.sendall(b"GET / HTTP/1.0\r\n\r\n")
                        try:
                            self.assertEqual(raw.recv(64), b"")
                        except ConnectionResetError:
                            pass
                    session.result(timeout=3)
                    server.server_close()
                    handler.assert_not_called()
