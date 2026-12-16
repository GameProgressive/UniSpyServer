from core.settings import runtime_options
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from backends.routers.home import app
from core.contracts.gateway import Request
from core.contracts.listeners import ENDPOINTS
from core.contracts.routes import ROUTES
from frontends.library.network.envelope import bind_sender
from frontends.library.transport import gateway as rpc

TOKEN = "t" * 48


class GatewayTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(runtime_options, UNISPY_GATEWAY_RPC_TOKEN=TOKEN))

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
        with patch.dict(runtime_options, UNISPY_GATEWAY_RPC_TOKEN=""):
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
        with patch.dict(runtime_options, UNISPY_GATEWAY_RPC_TOKEN=TOKEN):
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
