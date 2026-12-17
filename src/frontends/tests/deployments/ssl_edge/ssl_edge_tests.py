"""SSL Edge configuration, certificate selection and live loopback transfers."""

from core.settings import runtime_options
import logging
import socket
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
from frontends.deployments.ssl_edge.config import EdgeConfig
from frontends.deployments.ssl_edge.edge import Edge
from frontends.library.abstractions.connections import ServerParams
from frontends.library.network.http_handler import (
    HttpClient,
    HttpHandler,
    _ThreadingHTTPServer,
)
from frontends.library.network.tls.acceptor import TlsAcceptor
from frontends.library.network.tls.config import TlsConfig
from frontends.library.network.tls.legacy import Identity
from .legacy_ssl_tests import console_client


def _identity(folder: Path, host: str) -> tuple[Path, Path]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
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


def _receive(sock: socket.socket, length: int) -> bytes:
    result = bytearray()
    while len(result) < length:
        data = sock.recv(length - len(result))
        if not data:
            break
        result.extend(data)
    return bytes(result)


class EdgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = Path(cls.enterClassContext(TemporaryDirectory()))
        cls.default = _identity(directory, "default.test")
        cls.other = _identity(directory, "other.test")

    def setUp(self):
        self.pool = self.enterContext(ThreadPoolExecutor(max_workers=2))
        self.listener = self.enterContext(socket.create_server(("127.0.0.1", 0)))
        self.listener.settimeout(3)
        self.upstream = self.enterContext(socket.create_server(("127.0.0.1", 0)))
        self.upstream.settimeout(3)

    def _config(self, **values: str):
        env = {
            "UPSTREAM_ADDR": f"localhost:{self.upstream.getsockname()[1]}",
            "IDLE_TIMEOUT_SECS": "3",
            "MODERN_CERT_FILE": str(self.default[0]),
            "MODERN_KEY_FILE": str(self.default[1]),
            **values,
        }
        return EdgeConfig.from_config(
            {"UNISPY_SSL_EDGE_" + k: v for k, v in env.items()}
        )

    def _serve(self, edge: Edge):
        conn, _ = self.listener.accept()
        with conn:
            edge.handle(conn)

    def _open(self, host: str, cert: Path, version=ssl.TLSVersion.MAXIMUM_SUPPORTED):
        root = ssl.create_default_context(cafile=cert)
        root.maximum_version = version
        sock = self.enterContext(
            socket.create_connection(self.listener.getsockname(), timeout=3)
        )
        return self.enterContext(
            root.wrap_socket(sock, server_hostname=host, suppress_ragged_eofs=False)
        )

    def test_shared_listener_and_quic_identity(self):
        from frontends.gamespy.protocols.quic_relay.applications.path import (
            Identity as PeerIdentity,
        )
        from frontends.library.network.tls.identity import CERTIFICATE_PEM

        expected = ssl.PEM_cert_to_DER_cert(CERTIFICATE_PEM.decode("ascii"))
        self.assertEqual(PeerIdentity.der, expected)
        self.assertLessEqual(len(expected), 900)
        configs: list[TlsConfig] = [EdgeConfig.from_config({})]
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
                    server, _ = future.result(timeout=3)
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
        server = self.enterContext(_ThreadingHTTPServer(params, Echo, tls))
        for legacy in (False, True):
            with self.subTest(legacy=legacy):
                session = self.pool.submit(server.handle_request)
                raw = self.enterContext(
                    socket.create_connection(
                        ("127.0.0.1", server.server_port), timeout=3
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

    def test_validate_settings(self):
        self.assertEqual(
            self._config(BIND_ADDR="127.0.0.1:8443").bind_addr, ("127.0.0.1", 8443)
        )
        self.assertEqual(
            self._config(UPSTREAM_ADDR="[::1]:80").upstream_addr, ("::1", 80)
        )
        for value in (
            "0.0.0.0:80",
            "[::]:80",
            "localhost",
            "proxy:0",
            "host:65536",
            "http://bad:80",
            "bad host:80",
        ):
            with self.subTest(address=value), self.assertRaises(ValueError):
                self._config(UPSTREAM_ADDR=value)
        for args in [
            {"ALLOW_LEGACY": "1"},
            {"MODERN_KEY_FILE": ""},
            {"NDS_CERT_FILE": str(self.other[0])},
            {"BIND_ADDR": "localhost:80"},
            {"MAX_HTTP_BYTES": "0"},
            {"IDLE_TIMEOUT_SECS": "-1"},
            {"UPSTREAM_PROXY_PROTOCOL": "abc"},
            {"HOST_CERTS": "bad"},
            {"MODERN_HOST_CERTS": "abc=cert:key,ABC=cert:key"},
        ]:
            with self.subTest(settings=args), self.assertRaises(ValueError):
                self._config(**args)
        with self.assertRaises(ssl.SSLError):
            Edge(self._config(MODERN_KEY_FILE=str(self.other[1])))

    def test_sni_mixed_listener_routes_modern_with_proxy(self):
        config = self._config(
            ALLOW_LEGACY="1",
            CERT_FILE=str(self.default[0]),
            KEY_FILE=str(self.default[1]),
            MODERN_HOST_CERTS=f"OTHER.TEST={self.other[0]}:{self.other[1]}",
            UPSTREAM_PROXY_PROTOCOL="1",
            SCE_DNAS_UPSTREAM_ADDR="127.0.0.1:1",
        )
        edge = Edge(config)
        for name, trust, version in (
            ("other.test", self.other[0], ssl.TLSVersion.TLSv1_2),
            ("default.test", self.default[0], ssl.TLSVersion.MAXIMUM_SUPPORTED),
        ):
            session = self.pool.submit(self._serve, edge)
            client = self._open(name, trust, version)
            upstream = self.enterContext(self.upstream.accept()[0])
            upstream.settimeout(3)
            header = f"PROXY TCP4 127.0.0.1 127.0.0.1 {client.getsockname()[1]} {client.getpeername()[1]}\r\n".encode()
            request = b"GET / HTTP/1.0\r\nHost: arbitrary.invalid\r\n\r\n"
            client.sendall(request)
            self.assertEqual(
                _receive(upstream, len(header) + len(request)), header + request
            )
            answer = bytes(range(256)) * 1600
            upstream.sendall(answer)
            upstream.shutdown(socket.SHUT_WR)
            self.assertEqual(_receive(client, len(answer) + 1), answer)
            client.unwrap().close()
            session.result(timeout=4)

    def test_host_only_rejects_unknown_before_upstream(self):
        config = self._config(
            MODERN_CERT_FILE="",
            MODERN_KEY_FILE="",
            MODERN_HOST_CERTS=f"other.test={self.other[0]}:{self.other[1]}",
        )
        edge = Edge(config)
        session = self.pool.submit(self._serve, edge)
        with self.assertRaises(ssl.SSLError):
            self._open("default.test", self.default[0])
        with self.assertRaises(ssl.SSLError):
            session.result(timeout=4)
        self.upstream.setblocking(False)
        with self.assertRaises(BlockingIOError):
            self.upstream.accept()

    def test_host_only_serves_configured_name(self):
        edge = Edge(
            self._config(
                MODERN_CERT_FILE="",
                MODERN_KEY_FILE="",
                MODERN_HOST_CERTS=f"other.test={self.other[0]}:{self.other[1]}",
            )
        )
        session = self.pool.submit(self._serve, edge)
        client = self._open("other.test", self.other[0])
        server = self.enterContext(self.upstream.accept()[0])
        server.settimeout(3)
        data = bytes(range(256)) * 1400
        client.sendall(data)
        self.assertEqual(_receive(server, len(data)), data)
        server.shutdown(socket.SHUT_WR)
        self.assertEqual(client.recv(1), b"")
        client.unwrap().close()
        session.result(timeout=4)

    def test_cumulative_input_limit(self):
        session = self.pool.submit(self._serve, Edge(self._config(MAX_HTTP_BYTES="5")))
        client = self._open("default.test", self.default[0])
        upstream = self.enterContext(self.upstream.accept()[0])
        upstream.settimeout(3)
        for data in (b"ab", b"cde"):
            client.sendall(data)
            self.assertEqual(_receive(upstream, len(data)), data)
        client.sendall(b"f")
        with self.assertRaisesRegex(ValueError, "limit"):
            session.result(timeout=4)
        self.assertEqual(upstream.recv(1), b"")

    def test_idle_connection_is_closed_before_upstream(self):
        edge = Edge(self._config(CLIENT_HELLO_TIMEOUT_SECS="1"))
        session = self.pool.submit(self._serve, edge)
        with socket.create_connection(self.listener.getsockname(), timeout=3) as client:
            with self.assertRaises(TimeoutError):
                session.result(timeout=3)
            self.assertEqual(client.recv(1), b"")
        self.upstream.setblocking(False)
        with self.assertRaises(BlockingIOError):
            self.upstream.accept()

    def test_dnas_certificate_and_upstream_receive_no_proxy_header(self):
        dnas = self.enterContext(socket.create_server(("127.0.0.1", 0)))
        dnas.settimeout(3)
        config = self._config(
            ALLOW_LEGACY="1",
            CERT_FILE=str(self.default[0]),
            KEY_FILE=str(self.default[1]),
            SCE_DNAS_CERT_FILE=str(self.other[0]),
            SCE_DNAS_KEY_FILE=str(self.other[1]),
            UPSTREAM_PROXY_PROTOCOL="1",
            SCE_DNAS_UPSTREAM_ADDR=f"127.0.0.1:{dnas.getsockname()[1]}",
        )
        session = self.pool.submit(self._serve, Edge(config))
        sock = self.enterContext(
            socket.create_connection(self.listener.getsockname(), timeout=3)
        )
        client = console_client(sock, Identity.load(*self.other), dnas=True)
        server = self.enterContext(dnas.accept()[0])
        server.settimeout(3)
        client.sendall(b"dnas")
        client.shutdown(socket.SHUT_WR)
        self.assertEqual(_receive(server, 5), b"dnas")
        server.sendall(b"after half-close")
        server.shutdown(socket.SHUT_WR)
        self.assertEqual(client.recv(64), b"after half-close")
        self.assertEqual(client.recv(64), b"")
        session.result(timeout=4)
        self.upstream.setblocking(False)
        with self.assertRaises(BlockingIOError):
            self.upstream.accept()

    def test_console_disabled_by_default(self):
        config = self._config(
            CERT_FILE=str(self.default[0]), KEY_FILE=str(self.default[1])
        )
        session = self.pool.submit(self._serve, Edge(config))
        client = self.enterContext(
            socket.create_connection(self.listener.getsockname(), timeout=3)
        )
        with self.assertRaises((AssertionError, OSError)):
            console_client(client, Identity.load(*self.default))
        with self.assertRaises(ssl.SSLError):
            session.result(timeout=4)
        self.upstream.setblocking(False)
        with self.assertRaises(BlockingIOError):
            self.upstream.accept()

    def test_shutdown_stops_idle_upstream_after_client_half_close(self):
        config = self._config(
            ALLOW_LEGACY="1",
            CERT_FILE=str(self.default[0]),
            KEY_FILE=str(self.default[1]),
            IDLE_TIMEOUT_SECS="10",
        )
        edge = Edge(config)
        session = self.pool.submit(self._serve, edge)
        sock = self.enterContext(
            socket.create_connection(self.listener.getsockname(), timeout=3)
        )
        client = console_client(sock, Identity.load(*self.default))
        server = self.enterContext(self.upstream.accept()[0])
        server.settimeout(3)
        client.shutdown(socket.SHUT_WR)
        self.assertEqual(server.recv(1), b"")
        edge.close()
        edge.close()
        self.assertEqual(client.recv(1), b"")
        session.result(timeout=2)
