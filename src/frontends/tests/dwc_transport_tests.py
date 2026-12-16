"""Tests for the DWC process boundary and live listener framing."""

import os
import secrets
import socket
import struct
import unittest
from email.message import Message
from unittest.mock import patch

import requests
from fastapi.testclient import TestClient
from pydantic import ValidationError

from backends.protocols.dwc.nas.handlers import NASHandler
from backends.routers.home import app
from core.contracts.dwc import services as dwc
from core.contracts.dwc.http import Request, Response
from core.contracts.dwc.services import ServiceName
from frontends.dwc import server_launcher as launcher
from frontends.dwc import transport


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
        rate = transport.RateLimit(1)
        with patch(
            "frontends.library.network.http_wire.monotonic", side_effect=[2, 2, 2, 3]
        ):
            self.assertTrue(rate.accept("127.0.0.1"))
            self.assertFalse(rate.accept("127.0.0.1"))
            self.assertTrue(rate.accept("127.0.0.2"))
            self.assertTrue(rate.accept("127.0.0.1"))

    def test_launch_settings(self):
        self.assertEqual(set(launcher.LISTENERS), set(ServiceName))
        with patch.dict(
            os.environ,
            UNISPY_DWC_SERVICES="NAS,GameStats2",
            UNISPY_NAS_BIND="[::1]:8000",
            UNISPY_DWC_RPC_TOKEN="",
        ):
            self.assertEqual(launcher.selected(), [ServiceName.NAS, ServiceName.STATS])
            config = launcher.configuration(ServiceName.NAS)
            self.assertEqual(
                (config.protocol, config.listening_address, config.listening_port),
                ("dwc", "::1", 8000),
            )
            with self.assertRaises(ValueError):
                launcher.services()
            for invalid in ("nas,NAS", "typo"):
                os.environ["UNISPY_DWC_SERVICES"] = invalid
                with self.assertRaises(ValueError):
                    launcher.selected()

    def test_rpc_verifies_trust_before_parsing(self):
        client = TestClient(app)
        self.addCleanup(client.close)
        route = "/DWC/NAS/PacketHandler"
        with patch.dict(os.environ, UNISPY_DWC_RPC_TOKEN=""):
            self.assertEqual(client.post(route, content=b"bad").status_code, 404)
            key = secrets.token_hex(32)
            os.environ["UNISPY_DWC_RPC_TOKEN"] = key
            auth = "Bearer " + key
            self.assertEqual(client.post(route, content=b"bad").status_code, 403)
            self.assertEqual(
                client.post(route, headers=[("authorization", auth)] * 2).status_code,
                403,
            )
            client.headers["authorization"] = auth
            self.assertEqual(client.post(route, content=b"bad").status_code, 400)
            self.assertEqual(client.post(route, content=bytes(320000)).status_code, 413)
            with patch.object(
                NASHandler, "_process", return_value=Response(body=b"\0\xff")
            ) as spy:
                msg = Request(method="GET", path="/")
                from uuid import uuid4

                from frontends.library.network.envelope import bind_sender

                reply = bind_sender(
                    lambda url, data: client.post(url, json=data),
                    uuid4(),
                    msg.client_ip,
                    1234,
                )(route, msg.model_dump(mode="json"))
                self.assertEqual(
                    Response.model_validate(reply.json()["result"]).body, b"\0\xff"
                )
                self.assertEqual(spy.call_args.args[-1].path, msg.path)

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
        var = f"UNISPY_{launcher.LISTENERS[name][0]}_BIND"
        with patch.dict(os.environ, {var: "127.0.0.1:0"}):
            from frontends.dwc.registry import service_type

            service = service_type(name)(name)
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
