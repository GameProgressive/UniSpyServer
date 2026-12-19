import http.client
import logging
import ssl
import unittest
from unittest.mock import patch
from uuid import uuid4

from core.listener import LogWriter, ServerConfig
from frontends.library.abstractions.server_launcher import ServiceBase, shared_http
from frontends.library.network.http_handler import HttpClient, HttpService
from frontends.web.app import Entry, SharedFactory
from frontends.web.router import Router


class Echo(HttpClient):
    def on_http_request(self, handler):
        body = handler.read_body(1024)
        handler.send_response(200)
        handler.send_header("X-Port", str(self.server_config.listening_port))
        handler.send_header("X-Client", str(self.connection.remote_port))
        handler.send_header("Content-Length", str(len(body)))
        handler.end_headers()
        handler.wfile.write(body)


class WebTests(unittest.TestCase):
    def test_routes(self):
        targets = {
            k: k for k in ("NAS", "PokemonGTS", "PokemonPlaza", "WebServices", "DLS1")
        }
        router = Router(targets, {"login.example": "NAS"})
        self.assertEqual(router.resolve("LOGIN.example:80", "/x"), "NAS")
        self.assertEqual(router.resolve("nas.nintendowifi.net", "/ac"), "NAS")
        self.assertEqual(
            router.resolve("test.gamespy.com", "/AuthService/login"), "WebServices"
        )
        self.assertEqual(
            router.resolve("", "/pokemondpds/web/enc/lobby/test"), "PokemonPlaza"
        )
        self.assertEqual(router.resolve("", "/download?id=1"), "DLS1")
        self.assertIsNone(router.resolve("badgamespy.com", "/AuthService/login"))
        self.assertIsNone(router.resolve("", "/downloaded"))
        self.assertIsNone(router.resolve("nas.unispy.test", "/%69nternal/keys"))
        with self.assertRaises(ValueError):
            Router(targets, {"invalid": "URS"})

    def test_shared_connections(self):
        self.enterContext(
            patch(
                "core.log_manager.LogManager.create",
                return_value=LogWriter(logging.getLogger("shared-test")),
            )
        )
        token = shared_http.set(("127.0.0.1", 80))
        try:
            service = ServiceBase(
                ServerConfig(
                    protocol="dwc",
                    server_name="NAS",
                    server_id=uuid4(),
                    listening_address="127.0.0.1",
                    listening_port=8090,
                ),
                Echo,
                HttpService,
            )
        finally:
            shared_http.reset(token)
        self.addCleanup(service.stop)
        self.assertFalse(hasattr(service, "_network_server"))
        router = Router({"NAS": service.shared_params})
        entries = []
        for secure in (False, True):
            entry = Entry("127.0.0.1", 0, secure, router)
            entries.append(entry)
            self.addCleanup(entry.stop)
            entry.start()
            port = entry.config.listening_port
            if secure:
                from frontends.library.network.tls.identity import CERTIFICATE_PEM

                context = ssl.create_default_context(cadata=CERTIFICATE_PEM.decode())
                context.check_hostname = False
                conn = http.client.HTTPSConnection(
                    "127.0.0.1", port, timeout=4, context=context
                )
            else:
                conn = http.client.HTTPConnection("127.0.0.1", port, timeout=4)
            self.addCleanup(conn.close)
            conn.connect()
            assert conn.sock
            peer = conn.sock.getsockname()[1]
            conn.request(
                "POST", "/ac?demo=1", b"a\x00\xff", {"Host": "nas.nintendowifi.net"}
            )
            reply = conn.getresponse()
            self.assertEqual(reply.status, 200)
            self.assertEqual(reply.getheader("X-Port"), str(port))
            self.assertEqual(reply.getheader("X-Client"), str(peer))
            self.assertEqual(reply.read(), b"a\x00\xff")
            self.assertEqual(service.config.listening_port, 80)
        with patch("core.log_manager.LogManager.configure_widths"):
            table = SharedFactory([service, *entries])._startup_table()
        rows = {row[1]: row[2:] for row in table.rows}
        self.assertEqual(rows["NintendoAuthenticationServer"], ["Shared", "", ""])
        for entry, transport in zip(entries, ("HTTP", "HTTPS"), strict=True):
            self.assertEqual(
                rows[entry.config.server_name],
                [transport, "127.0.0.1", str(entry.config.listening_port)],
            )
