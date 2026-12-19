"""Check every mounted application HTTP endpoint, including hidden routes."""

from inspect import isclass
from unittest import TestCase
from unittest.mock import Mock
from uuid import NAMESPACE_URL, uuid5

from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError

import backends.library.abstractions.contracts as lib
import core.contracts.base as core
from backends.routers.home import app
from core.contracts.gamespy.account_web_requests import AccountWebRequest
from core.contracts.nintendo_wifi_connection.pokemon_global_terminal_requests import (
    PokemonGlobalTerminalRequest,
)
from frontends.library.network.envelope import bind_sender


def routes(root):
    for route in root.routes:
        if hasattr(route, "original_router"):
            yield from routes(route.original_router)
        elif isinstance(route, APIRoute):
            yield route


class EnvelopeTests(TestCase):
    def test_post_contracts(self):
        endpoints = list(routes(app))
        self.assertTrue(
            any(r.path == "/internal/partner-auth/resolve" for r in endpoints)
        )
        for route in endpoints:
            with self.subTest(path=route.path):
                self.assertEqual(route.methods, {"POST"})
                self.assertFalse(route.dependant.query_params)
                self.assertIsNotNone(route.body_field)
                assert route.body_field is not None
                request = route.body_field.field_info.annotation
                if not isclass(request) or not issubclass(request, lib.RequestBase):
                    self.fail("Missing backend request model")
                self.assertEqual(set(request.model_fields), {"info", "data"})
                self.assertEqual(request.model_config.get("extra"), "forbid")
                self.assertIs(request.model_fields["info"].annotation, core.ClientInfo)
                self.assertTrue(
                    all(field.is_required() for field in request.model_fields.values())
                )

                payload = request.model_fields["data"].annotation
                if isclass(payload) and issubclass(payload, BaseModel):
                    command = payload.model_fields.get("command")
                    if command and isclass(command.annotation):
                        self.assertFalse(issubclass(command.annotation, BaseModel))

    def test_legacy_commands_round_trip_as_flat_data(self):
        for model, fields in (
            (AccountWebRequest, {"pid": 9, "players": [bytes([0, 255])]}),
            (
                PokemonGlobalTerminalRequest,
                {"pid": 9, "op": 240, "content": bytes([0, 255])},
            ),
        ):
            with self.subTest(model=model):
                legacy = dict(
                    method="POST",
                    path="/",
                    headers={"host": "example.test"},
                    command={"headers": {}, **fields},
                )
                request = model.model_validate(legacy)
                data = request.model_dump()
                self.assertNotIn("command", data)
                self.assertEqual(data["headers"], legacy["headers"])
                for key, value in fields.items():
                    self.assertEqual(data[key], value)
                self.assertEqual(
                    model.model_validate_json(request.model_dump_json()), request
                )
                with self.assertRaises(ValidationError):
                    model.model_validate({**legacy, "pid": 10})
                with self.assertRaises(ValidationError):
                    model.model_validate(
                        {**legacy, "command": {**fields, "client_ip": "192.0.2.1"}}
                    )

    def test_health_envelope(self):
        info = dict(
            server_id="00000000-0000-4000-8000-000000000001",
            client_ip="127.0.0.1",
            client_port=8080,
        )
        client = TestClient(app)
        self.addCleanup(client.close)
        self.assertEqual(client.get("/health").status_code, 405)
        self.assertEqual(
            client.post("/health", json=dict(info=info, data={})).status_code, 200
        )
        for invalid in [
            {},
            {"info": info},
            {"data": {}},
            dict(info=info, data={}, other=1),
            dict(info=dict(info, client_port=0), data={}),
        ]:
            self.assertEqual(client.post("/health", json=invalid).status_code, 400)

    def test_client_info_comes_from_listener(self):
        send = Mock()
        sid = uuid5(NAMESPACE_URL, "test")
        post = bind_sender(send, sid, "192.0.2.4", 1234)
        post("/test", {"value": 3, "client_port": 9999, "client_ip": "bad"})
        path, body = send.call_args.args
        self.assertEqual(path, "/test")
        self.assertEqual(
            body,
            {
                "info": {
                    "server_id": str(sid),
                    "client_ip": "192.0.2.4",
                    "client_port": 1234,
                },
                "data": {"value": 3},
            },
        )
        with self.assertRaises(ValidationError):
            lib.RequestBase.model_validate(
                dict(body, page=1, data={"raw_request": "", "command_name": "test"})
            )
        with self.assertRaises(ValidationError):
            core.ClientInfo.model_validate(dict(body["info"], client_port=0))

    def test_peer_binding_round_trip(self):
        from backends.protocols.nintendo_wifi_connection.game_stats_2.requests import (
            GameStats2Request,
        )

        info = core.ClientInfo(
            server_id=uuid5(NAMESPACE_URL, "dwc"),
            client_ip="192.0.2.5",
            client_port=9000,
        )
        data = {"method": "GET", "path": "/test", "fields": {}}
        for key, value in [("client_ip", "127.0.0.1"), ("client_port", 9999)]:
            with self.assertRaises(ValidationError):
                GameStats2Request.model_validate(
                    dict(info=info, data={**data, key: value})
                )
        model = GameStats2Request.model_validate(dict(info=info, data=data))
        self.assertEqual(model.data.client_ip, info.client_ip)
        self.assertNotIn("client_ip", model.model_dump()["data"])
        self.assertEqual(GameStats2Request.model_validate(model), model)
        self.assertEqual(
            GameStats2Request.model_validate_json(model.model_dump_json()), model
        )

    def test_natneg_replaces_independent_relay(self):
        paths = {route.path for route in routes(app)}
        self.assertIn("/GameSpy/NatNegotiation/ConnectHandler", paths)
        self.assertNotIn("/GameSpy/GameTrafficRelay/Heartbeat", paths)
