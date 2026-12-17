import socket
import struct
import unittest
from email.message import Message
from unittest.mock import patch

import requests
from pydantic import ValidationError

from core.configs import CONFIG
from core.contracts.nintendo_wifi_connection import services as dwc
from core.contracts.nintendo_wifi_connection.http import Request, Response
from core.contracts.nintendo_wifi_connection.services import ServiceName
from core.settings import runtime_options
from frontends.nintendo_wifi_connection import server_launcher as launcher
from frontends.nintendo_wifi_connection import transport
from frontends.library.network.http_wire import RateLimit


class BoundaryTests(unittest.TestCase):
    def test_binary_message_and_header_policy(self):
        message = Request(
            method="POST",
            path="/ac",
            headers={"authorization": "private"},
            body=bytes(range(256)),
            query="secret",
        )
        self.assertNotIn("private", repr(message))
        self.assertNotIn("secret", repr(message))
        self.assertEqual(
            Request.model_validate_json(message.model_dump_json()), message
        )
        for headers in ({"x": "bad\nheader"}, {"malformed:header": "value"}):
            with self.assertRaises(ValidationError):
                Response(headers=headers)
        with self.assertRaises(ValidationError):
            Request(method="GET", path="https://invalid.example/")
        headers = Message()
        for name in ("If-None-Match", "If-Modified-Since", "X-Forwarded-For"):
            headers[name] = "a"
            headers[name] = "b"
        self.assertEqual(transport.request_headers(headers), {"if-none-match": "a, b"})
        headers["Authorization"] = "Bearer 1"
        headers["Authorization"] = "Bearer 2"
        with self.assertRaises(ValueError):
            transport.request_headers(headers)

    def test_rate_limit(self):
        rate = RateLimit(1)
        with patch(
            "frontends.library.network.http_wire.monotonic", side_effect=[2, 2, 2, 3]
        ):
            self.assertTrue(rate.accept("127.0.0.1"))
            self.assertFalse(rate.accept("127.0.0.1"))
            self.assertTrue(rate.accept("127.0.0.2"))
            self.assertTrue(rate.accept("127.0.0.1"))

    def test_launch_settings(self):
        self.assertEqual(set(launcher.RATE_PREFIXES), set(ServiceName))
        with patch.dict(
            runtime_options,
            UNISPY_DWC_SERVICES="NAS,GameStats2",
        ):
            self.assertEqual(launcher.selected(), [ServiceName.NAS, ServiceName.STATS])
            config = CONFIG.servers["NAS"]
            self.assertEqual(
                (config.protocol, config.server_name, config.listening_port),
                ("dwc", "NAS", 8090),
            )
            with patch.object(launcher, "build") as build:
                launcher.services()
                build.assert_called_once()
            for invalid in ("nas,NAS", "typo"):
                runtime_options["UNISPY_DWC_SERVICES"] = invalid
                with self.assertRaises(ValueError):
                    launcher.selected()

    def test_scope_and_transport_checks(self):
        frame = Request(
            method="TCP", path="/gen5", body=struct.pack("<I", 320) + bytes(316)
        )
        self.assertEqual(dwc.check_packet(ServiceName.NAS, frame), 405)
        self.assertEqual(dwc.check_packet(ServiceName.GEN4, frame), 400)
        large = Request(method="POST", path="/ac", body=bytes(16385))
        self.assertEqual(dwc.check_packet(ServiceName.NAS, large), 413)
        for path, name in (
            ("/syachi2ds/web/worldexchange/info.asp", ServiceName.GTS),
            ("/pokemondpds/web/enc/lobby/getSchedule.asp", ServiceName.PLAZA),
            ("/game/web/client/get2.asp", ServiceName.STATS),
        ):
            self.assertEqual(dwc.target(ServiceName.STATS, path), name)
            self.assertEqual(dwc.target(ServiceName.NAS, path), ServiceName.NAS)


class SocketTests(unittest.TestCase):
    def launch(self, name):
        with patch.object(CONFIG.servers[name], "listening_port", 0):
            from frontends.nintendo_wifi_connection.registry import service_type

            service = service_type(name)()
        self.addCleanup(service.stop)
        service.start()
        return service.config.listening_port

    def test_real_http_listener(self):
        port = self.launch(ServiceName.WAPP)
        url = f"http://127.0.0.1:{port}/asset?x=%2F"
        with patch.object(
            transport.ConsoleClient,
            "exchange",
            autospec=True,
            return_value=Response(
                body=bytes(range(256)),
                headers={
                    "Server": "WiiApp",
                    "Content-Length": "1",
                    "Transfer-Encoding": "chunked",
                },
            ),
        ) as call:
            response = requests.post(
                url, data=b"a\xff", headers={"X-Forwarded-For": "192.0.2.8"}, timeout=3
            )
            self.assertEqual(response.content, bytes(range(256)))
            self.assertEqual(response.headers["Server"], "WiiApp")
            self.assertEqual(response.headers["Content-Length"], "256")
            msg = call.call_args.args[2]
            self.assertEqual(
                (msg.method, msg.path, msg.query, msg.client_ip, msg.body),
                ("POST", "/asset", "x=%2F", "127.0.0.1", b"a\xff"),
            )
            self.assertNotIn("x-forwarded-for", msg.headers)

    def test_reject_unbounded_posts_before_dispatch(self):
        port = self.launch(ServiceName.NAS)
        with patch.object(transport.ConsoleClient, "exchange", autospec=True) as call:
            for headers, expected in [
                (b"Content-Length: 0\r\nContent-Length: 0", 400),
                (b"Transfer-Encoding: chunked", 400),
                (b"Content-Length: 16385", 413),
            ]:
                with socket.create_connection(("127.0.0.1", port), timeout=2) as conn:
                    conn.sendall(b"POST /ac HTTP/1.0\r\n" + headers + b"\r\n\r\n")
                    self.assertEqual(
                        int(conn.makefile("rb").readline().split()[1]), expected
                    )
            call.assert_not_called()

    def test_terminal_reads_exactly_one_frame(self):
        port = self.launch(ServiceName.GEN4)
        frame = struct.pack("<I", 320) + bytes(316)
        with patch.object(
            transport.ConsoleClient,
            "exchange",
            autospec=True,
            return_value=Response(body=b"\x01\xfe"),
        ) as call:
            with socket.create_connection(("127.0.0.1", port), timeout=2) as conn:
                for part in (frame[:1], frame[1:5], frame[5:]):
                    conn.sendall(part)
                self.assertEqual(conn.makefile("rb").read(), b"\x01\xfe")
            call.assert_called_once()
            self.assertEqual(
                call.call_args.args[1:3],
                (ServiceName.GEN4, Request(method="TCP", path="/gen4", body=frame)),
            )
            self.assertGreater(call.call_args.args[0].connection.remote_port, 0)
