from core.settings import runtime_options
import secrets
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backends.protocols.dwc.nas.handlers import NASHandler
from backends.routers.home import app
from core.contracts.dwc.http import Request, Response


class BoundaryTests(unittest.TestCase):
    def test_rpc_verifies_trust_before_parsing(self):
        client = TestClient(app)
        self.addCleanup(client.close)
        route = "/DWC/NAS/PacketHandler"
        with patch.dict(runtime_options, UNISPY_DWC_RPC_TOKEN=""):
            self.assertEqual(client.post(route, content=b"bad").status_code, 404)
            key = secrets.token_hex(32)
            runtime_options["UNISPY_DWC_RPC_TOKEN"] = key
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
