"""Check the trusted protocol boundary, selectors and listener lifecycle."""

import os
import socket
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from pydantic import ValidationError

from backends.routers.home import app
from core.contracts.gateway import Delivery, Request, Response
from core.contracts.listeners import ENDPOINTS
from core.contracts.routes import ROUTES
from frontends.deployments import launcher
from frontends.library.network.envelope import bind_sender
from frontends.library.network.stream import Channel, Peers, packet_size
from frontends.library.transport import gateway as rpc

TOKEN = "t" * 48
HOST = "127.0.0.1"


class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, UNISPY_GATEWAY_RPC_TOKEN=TOKEN))

    def test_rpc(self):
        client = TestClient(app)
        self.addCleanup(client.close)
        prefix = "/internal/protocols/"
        auth = {"Authorization": "Bearer " + TOKEN}
        path = ROUTES["PublicAPI"]
        self.assertEqual(client.post(prefix + "Unknown", headers=auth).status_code, 404)
        self.assertEqual(client.post(path, content=b"garbage").status_code, 403)
        self.assertEqual(
            client.post(path, headers=auth, content=b"garbage").status_code, 400
        )
        msg = Request(method="GET", path="/healthz").model_dump_json()
        self.assertEqual(
            client.post(
                "/SCE/NP/ConnectHandler", headers=auth, content=msg
            ).status_code,
            400,
        )
        self.assertEqual(
            client.post(
                ROUTES["DNAS"], headers=auth, content=bytes(400000)
            ).status_code,
            413,
        )
        self.assertEqual(client.post(path, headers=auth, content=msg).status_code, 400)

        def post(route, envelope):
            self.assertEqual(route, path)
            self.assertFalse(envelope.get("body"))
            self.assertFalse(envelope.get("query"))
            self.assertEqual(
                envelope["data"]["command"]["pairs"], [["key", "one"], ["key", "two"]]
            )
            response = client.post(route, headers=auth, json=envelope)
            self.assertEqual(response.status_code, 200)
            return response.json()["result"]

        from frontends.deployments.registry import service_type
        from frontends.tests.support.replay import adapted, client_for

        duplicate = adapted(
            "PublicAPI",
            Request(
                method="GET", path="/healthz", query="key=one&key=two", client_port=1024
            ),
            bind_sender(post, uuid4(), "127.0.0.1", 1024),
        )
        self.assertEqual(duplicate.status, 400)
        with patch.object(
            rpc,
            "send",
            side_effect=lambda route, envelope: client.post(
                route, headers=auth, json=envelope
            ).json()["result"],
        ):
            request = Request(method="GET", path="/healthz", client_port=1024)
            peer = client_for(
                service_type("PublicAPI").protocol_client, "PublicAPI", request
            )
            assert isinstance(peer, rpc.GatewayClient)
            self.assertEqual(
                peer.exchange(request).body,
                b'{"status":"ok"}',
            )
        with patch.dict(os.environ, UNISPY_GATEWAY_RPC_TOKEN=""):
            self.assertEqual(
                client.post(path, headers=auth, content=msg).status_code, 404
            )
        for name in ENDPOINTS:
            from frontends.tests.support.command_contracts import SERVICES

            module = ENDPOINTS[name].module
            if module in SERVICES:
                prefix, api = SERVICES[module]
                for op in api.REQUESTS:
                    self.assertIn(f"{prefix}/{op}Handler", app.openapi()["paths"])
            else:
                self.assertIn(ROUTES[name], app.openapi()["paths"])

    def test_selection_and_limits(self):
        with patch.dict(
            os.environ, UNISPY_SCE_SERVICES="dme,np", UNISPY_DME_BIND="[::1]:5000"
        ):
            self.assertEqual(
                launcher.selected("sce"), ["DME", "DMEUDP", "DMENat", "NP", "NPUDP"]
            )
            self.assertEqual(launcher.endpoints("DME")[0].listening_address, "::1")
        for key, value in (
            ("UNISPY_CNC_MANGLER_BIND", "0.0.0.0:4321"),
            ("UNISPY_CNC_MANGLER_BIND", "127.0.0.1:65535"),
        ):
            with patch.dict(os.environ, {key: value}), self.assertRaises(ValueError):
                launcher.endpoints("CNCMangler")
        with (
            patch.dict(os.environ, UNISPY_EA_SERVICES="DME"),
            self.assertRaises(ValueError),
        ):
            launcher.selected("ea")
        for name, data in (
            ("FESL", b"fsys" + bytes(8)),
            ("MLS", b"\x80\x01\x20"),
            ("NP", bytes(5)),
        ):
            with self.assertRaises(ValueError):
                packet_size(ENDPOINTS[name], bytearray(data))
        self.assertEqual(packet_size(ENDPOINTS["MLS"], bytearray(b"\x80\1\0")), 8)
        self.assertIsNone(packet_size(ENDPOINTS["NP"], bytearray(b"\x01")))
        with self.assertRaises(ValidationError):
            Delivery(host="some.domain", port=9)
        with self.assertRaises(ValidationError):
            Response(cookies=["x=a\nother: bad"])

    def test_http_boundaries(self):
        with patch.dict(
            os.environ, UNISPY_EA_SERVICES="Crysis2", UNISPY_CRYSIS2_BIND="127.0.0.1:0"
        ):
            (service,) = launcher.services("ea")
        self.addCleanup(service.stop)
        service.start()

        def raw(body):
            with socket.create_connection(
                (HOST, service.config.listening_port), timeout=3
            ) as sock:
                sock.sendall(
                    b"POST /test?query=c HTTP/1.0\r\nTransfer-Encoding: chunked\r\nX-Forwarded-For: 192.0.2.20\r\n"
                    + body
                )
                sock.shutdown(socket.SHUT_WR)
                with sock.makefile("rb") as stream:
                    return stream.read()

        with patch.object(
            rpc.GatewayClient,
            "exchange",
            autospec=True,
            return_value=Response(body=b"OK", cookies=["one=1", "two=2"]),
        ) as send:
            self.assertIn(b"400", raw(b"Content-Length: 2\r\n\r\nxx"))
            self.assertIn(b"400", raw(b"\r\n1\r\nzX\r\n0\r\n\r\n"))
            self.assertIn(b"413", raw(b"\r\n4000001\r\n"))
            send.assert_not_called()
            reply = raw(b"\r\n2\r\nab\r\n1\r\n\xff\r\n0\r\n\r\n")
            self.assertTrue(reply.endswith(b"\r\n\r\nOK"))
            self.assertEqual(reply.count(b"Set-Cookie:"), 2)
            envelope = send.call_args.args[1]
            self.assertEqual(envelope.client_ip, HOST)
            self.assertNotIn("x-forwarded-for", envelope.headers)
            self.assertEqual(envelope.body, b"ab\xff")

    def test_delivery_scopes_and_wildcard(self):
        peers = Peers()
        with (
            socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender,
            socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as receiver,
        ):
            sender.bind(("0.0.0.0", 0))
            receiver.bind((HOST, 0))
            receiver.settimeout(2)
            peers.bind(ENDPOINTS["DMEUDP"], sender)
            message = Delivery(
                host=HOST,
                port=receiver.getsockname()[1],
                source_port=sender.getsockname()[1],
                body=b"udp",
            )
            peers.deliver(
                ENDPOINTS["NP"], HOST, message.model_copy(update={"body": b"wrong"})
            )
            peers.deliver(ENDPOINTS["DME"], HOST, message)
            self.assertEqual(receiver.recv(10), b"udp")
        a, b = socket.socketpair()
        with a, b:
            b.settimeout(2)
            peers.track("ea", "key", Channel(a))
            peers.deliver(
                ENDPOINTS["NP"], HOST, Delivery(connection_id="key", body=b"wrong")
            )
            peers.deliver(
                ENDPOINTS["Theater"],
                HOST,
                Delivery(connection_id="key", body=b"ok", close=True),
            )
            self.assertEqual(b.recv(10), b"ok")
            self.assertEqual(b.recv(10), b"")


class OperationRoutes(unittest.TestCase):
    def test_operation_routing(self):
        from core.contracts.dwc.form import encode_dwc_form
        from core.contracts.dwc.http import Request as ConsoleRequest
        from core.contracts.ea.frames import encode
        from core.contracts.routes import route_for

        paths = app.openapi()["paths"]
        for listener, packet, path in (
            (
                "NAS",
                ConsoleRequest(
                    method="POST", path="/ac", body=encode_dwc_form({"action": "login"})
                ),
                "/DWC/NAS/LoginHandler",
            ),
            (
                "FESL",
                Request(method="TCP", body=encode("acct", 1, {"TXN": "Login"})),
                "/EA/FESL/LoginHandler",
            ),
            (
                "Theater",
                Request(method="TCP", body=encode("CGAM", 1, {})),
                "/EA/Theater/CreateGameHandler",
            ),
        ):
            if listener == "NAS":
                self.assertEqual(route_for(listener, packet), path)
            else:
                from frontends.ea.library.frames import ea_command
                from frontends.tests.support.command_contracts import SERVICES

                prefix, api = SERVICES[ENDPOINTS[listener].module]
                assert isinstance(packet, Request)
                action = api.identify(packet.method, packet.path, ea_command(packet))
                self.assertEqual(f"{prefix}/{action}Handler", path)
            self.assertIn("post", paths[path])
        self.assertFalse(
            any(p.startswith(("/internal/protocols/", "/internal/dwc/")) for p in paths)
        )

    def test_wrong_operation_rejected(self):
        from core.contracts.ea.frames import encode

        packet = Request(method="TCP", body=encode("acct", 1, {"TXN": "Login"}))
        with patch.dict(os.environ, UNISPY_GATEWAY_RPC_TOKEN=TOKEN):
            client = TestClient(app)
            self.addCleanup(client.close)
            for path in ["/EA/FESL/HelloHandler", "/EA/FESL/DisconnectHandler"]:
                reply = client.post(
                    path,
                    json=packet.model_dump(mode="json"),
                    headers={"Authorization": "Bearer " + TOKEN},
                )
                self.assertEqual(reply.status_code, 400)


class BoundaryTests(unittest.TestCase):
    def test_event_channels_reject_client_data(self):
        import asyncio
        from unittest.mock import AsyncMock, Mock

        from backends.library.networks.websocket_manager import WebsocketManager
        from frontends.library.network.websocket import WebSocketListener

        async def check():
            manager = WebsocketManager()
            for event in ({"text": "request"}, {"bytes": b"request"}):
                socket = Mock(
                    accept=AsyncMock(),
                    receive=AsyncMock(
                        return_value={"type": "websocket.receive", **event}
                    ),
                    close=AsyncMock(),
                )
                await manager.accept_websocket(socket, "test")
                socket.close.assert_awaited_once_with(code=1008)
                self.assertIsNone(manager.get_websocket("test"))

        asyncio.run(check())
        with self.assertRaises(RuntimeError):
            WebSocketListener.__new__(WebSocketListener).publish_message("request")

    def test_dwc_decodes_terminal_without_forwarding_frame(self):
        import struct

        from core.contracts.dwc.http import Request as ConsoleRequest
        from core.contracts.dwc.http import Response as ConsoleResponse
        from core.contracts.dwc.services import ServiceName
        from frontends.dwc.protocols.terminal.contracts.terminal import crypt_gen4
        from frontends.tests.support.replay import console as dispatch

        frame = struct.pack("<IBB2xI", 320, 0xF0, 77, 1234) + bytes(308)

        def post(path, envelope):
            self.assertNotIn("body", envelope)
            self.assertEqual(envelope["command"]["pid"], 1234)
            self.assertEqual(envelope["command"]["op"], 0xF0)
            return ConsoleResponse(body=b"OK")

        response = dispatch(
            ServiceName.GEN4,
            ConsoleRequest(method="TCP", path="/gen4", body=crypt_gen4(frame)),
            post,
        )
        self.assertEqual(
            crypt_gen4(response.body), struct.pack("<IBB", 8, 0xF0, 77) + b"OK"
        )
