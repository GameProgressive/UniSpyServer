"""Verification of the public-listener to private-command boundary."""

from unittest import TestCase

from fastapi.testclient import TestClient

from backends.library.abstractions.handler_base import HandlerBase
from backends.routers.electronic_arts import fesl, theater
from backends.routers.home import app
from backends.routers.sony_computer_entertainment import (
    dme,
    medius_authentication_server as mas,
    medius_lobby_server as mls,
    medius_universe_information_server as muis,
    np,
)
from core.contracts.electronic_arts.frames import encode
from core.contracts.gateway import Request
from core.service_names import protocol_id
from frontends.sony_computer_entertainment.library.medius.wire import frame
from frontends.tests.support.command_contracts import SERVICES
from frontends.tests.support.replay import dispatch


class CommandRoutes(TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_command_bindings(self):
        paths = app.openapi()["paths"]
        services = {
            protocol_id(family, module.__name__.rsplit(".", 1)[-1]): module
            for family, routers in (
                ("ea", (fesl, theater)),
                ("sce", (np, muis, mas, mls, dme)),
            )
            for module in routers
        }
        self.assertEqual(set(SERVICES), set(services))
        for name, module in services.items():
            prefix, api = SERVICES[name]
            expected = {prefix + "/" + op + "Handler" for op in api.REQUESTS}
            actual = {path for path in paths if path.startswith(prefix + "/")}
            self.assertEqual(actual, expected)
            self.assertEqual(len(module.COMMANDS), len(expected))
            self.assertEqual(
                self.client.post(prefix + "/FrameHandler").status_code,
                404,
            )
            seen = set()
            for handler in module.COMMANDS:
                path = prefix + "/" + handler.__name__
                with self.subTest(path=path):
                    self.assertNotIn(path, seen)
                    seen.add(path)
                    self.assertIn("post", paths[path])
                    self.assertTrue(issubclass(handler, HandlerBase))
                    op = handler.__name__.removesuffix("Handler")
                    types = handler.__annotations__
                    self.assertIs(
                        types["_request"]
                        .model_fields["data"]
                        .annotation.model_fields["command"]
                        .annotation,
                        api.REQUESTS[op],
                    )
                    self.assertIs(
                        types["_result"],
                        types["response"].model_fields["result"].annotation,
                    )
                    self.assertEqual(
                        types["_result"].model_fields["operation"].default, op
                    )
                    self.assertTrue({"execute", "http", "run"} & vars(handler).keys())

    def test_mismatched_decoded_command(self):
        # Satisfy the outer Login contract while sending a system Hello.
        envelope = dict(
            listener="FESL",
            method="TCP",
            path="/client",
            server_port=18270,
            connection_id="example",
            command=dict(
                operation="Login",
                frame=dict(kind="fsys", identifier=1, fields={"TXN": "Hello"}),
            ),
        )
        envelope = dict(
            info=dict(
                server_id="00000000-0000-4000-8000-000000000001",
                client_ip="127.0.0.1",
                client_port=41000,
            ),
            data=envelope,
        )
        path = "/EA/FESL/LoginHandler"
        self.assertEqual(self.client.post(path, json=envelope).status_code, 400)

    def test_frontend_decodes_before_rest(self):
        calls = []

        def send(path, data):
            calls.append((path, data))
            return {"operation": "Login"}

        message = Request(method="TCP", body=encode("acct", 1, {"TXN": "Login"}))
        dispatch("FESL", message, send)
        self.assertEqual(len(calls), 1)
        path, data = calls[0]
        self.assertEqual(path, "/EA/FESL/LoginHandler")
        self.assertNotIn("body", data)
        self.assertEqual(data["data"]["frame"]["fields"], {"TXN": "Login"})

    def test_dme_validates_entire_batch_before_rest(self):
        calls = []

        def send(path, data):
            calls.append(path)
            return {"operation": data["data"]["operation"]}

        body = frame(22, bytes(17)) + frame(5, b"echo")
        dispatch("DMEUDP", Request(method="UDP", path="/dme", body=body + b"\0"), send)
        self.assertFalse(calls)
        dispatch("DMEUDP", Request(method="UDP", path="/dme", body=body), send)
        self.assertEqual(
            calls, ["/SCE/DME/BindAddressHandler", "/SCE/DME/EchoDatagramHandler"]
        )

    def test_medius_key_material_stays_local(self):
        channels = {}

        def send(path, data):
            self.assertFalse(
                {"game_key", "peer_key", "modulus", "exponent"} & data["data"].keys()
            )
            return {"operation": data["data"]["operation"]}

        packet = Request(method="OPEN", connection_id="test")
        dispatch("MAS", packet, send, channels=channels)
        self.assertIn(("mas", "test"), channels)
        dispatch(
            "MAS",
            packet.model_copy(update={"method": "CLOSE"}),
            send,
            channels=channels,
        )
        self.assertFalse(channels)
