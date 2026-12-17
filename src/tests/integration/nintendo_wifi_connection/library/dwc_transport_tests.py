import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backends.protocols.nintendo_wifi_connection.nintendo_authentication_server.handlers import (
    NASHandler,
)
from backends.routers.home import app
from core.contracts.nintendo_wifi_connection.http import Request
from core.contracts.nintendo_wifi_connection.nintendo_authentication_server_results import (
    NASResult,
)


class BoundaryTests(unittest.TestCase):
    def test_rest_envelope_and_size_limit_without_token(self):
        client = TestClient(app)
        self.addCleanup(client.close)
        route = "/DWC/NAS/PacketHandler"
        self.assertEqual(client.post(route, content=b"bad").status_code, 400)
        self.assertEqual(client.post(route, content=bytes(320000)).status_code, 413)
        with patch.object(
            NASHandler, "_process", return_value=NASResult(body=b"\0\xff")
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
                NASResult.model_validate(reply.json()["result"]).body, b"\0\xff"
            )
            self.assertEqual(spy.call_args.args[-1].path, msg.path)
