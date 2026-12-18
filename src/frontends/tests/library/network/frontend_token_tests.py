import json
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from core.configs import BackendEndpoint
from core.exceptions.general import UniSpyException
from frontends.library.network import frontend_token


class TransportTests(TestCase):
    def test_header_rotation(self):
        endpoint = BackendEndpoint(url="localhost:8080")
        config = SimpleNamespace(
            client=True, frontend=SimpleNamespace(backend=endpoint)
        )
        grant = frontend_token.FrontendToken()
        self.enterContext(patch.object(frontend_token, "CONFIG", config))
        self.assertEqual(grant.headers(endpoint.http_url + "/test"), {})
        endpoint.mode = "unispynet"
        self.assertEqual(endpoint.ws_url, "wss://localhost:8080")
        with self.assertRaises(UniSpyException):
            grant.headers(endpoint.http_url + "/test")
        instance = str(uuid4())
        for token in ["a.b.c", "a.b.d"]:
            grant.update(json.dumps({"instance_id": instance, "access_token": token}))
            for url in (endpoint.http_url, endpoint.ws_url):
                self.assertEqual(
                    grant.headers(url + "/test")["Authorization"], "Bearer " + token
                )
            headers = grant.headers(
                endpoint.ws_url + "/test", {"Authorization": "legacy"}
            )
            self.assertEqual(headers["Authorization"], "legacy")
            self.assertEqual(headers["X-UniSpy-Frontend"], "Bearer " + token)
        with self.assertRaises(ValueError):
            grant.update(
                json.dumps({"instance_id": str(uuid4()), "access_token": "a.b.c"})
            )
        for url in (
            "http://localhost:8080/path",
            "https://localhost:8080@other.invalid/",
        ):
            with self.assertRaises(UniSpyException):
                grant.headers(url)
