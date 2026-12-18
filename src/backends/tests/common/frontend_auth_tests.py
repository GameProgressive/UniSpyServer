import time
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import Depends, FastAPI, Request, WebSocket
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backends.services import frontend_auth as auth


class FrontendTests(TestCase):
    def setUp(self):
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        now = int(time.time())
        self.claims = {
            "iss": "https://example.org",
            "aud": "unispy-backend",
            "scope": "frontend:register frontend:access",
            "iat": now,
            "exp": now + 900,
            "sub": str(uuid4()),
            "instance_id": str(uuid4()),
            "frontend_id": str(uuid4()),
            "sid": str(uuid4()),
            "jti": str(uuid4()),
        }
        self.server = str(uuid4())
        self.body = {"info": {"server_id": self.server}}
        config = SimpleNamespace(mode="unispynet", origin=self.claims["iss"])
        self.config = config
        self.enterContext(
            patch.object(
                auth,
                "CONFIG",
                SimpleNamespace(
                    private=True, backend=SimpleNamespace(authentication=config)
                ),
            )
        )
        self.enterContext(
            patch.object(auth.Keys, "get", return_value=self.key.public_key())
        )
        self.owns = self.enterContext(patch.object(auth, "owns", return_value=True))
        app = FastAPI(dependencies=[Depends(auth.require_listener)])
        app.add_middleware(auth.FrontendAuth)

        @app.post("/business")
        def business(request: Request):
            return {"subject": auth.subject()}

        @app.websocket("/ws")
        async def ws(websocket: WebSocket):
            await websocket.accept()
            await websocket.close()

        self.app = app
        self.client = TestClient(app, base_url="https://testserver")

    def headers(self, **kwargs):
        token = jwt.encode(
            {**self.claims, **kwargs},
            self.key,
            algorithm="RS256",
            headers={"kid": "test"},
        )
        return {"Authorization": "Bearer " + token}

    def test_http(self):
        for headers in (
            {},
            self.headers(aud="unispynet"),
            self.headers(iss="https://other.invalid"),
            self.headers(exp=1),
            self.headers(scope="game:access"),
            self.headers(instance_id="bad"),
            self.headers(frontend_id="bad"),
        ):
            self.assertEqual(
                self.client.post(
                    "/business", headers=headers, json=self.body
                ).status_code,
                401,
            )
        self.assertEqual(
            TestClient(self.app)
            .post("/business", headers=self.headers(), json=self.body)
            .status_code,
            401,
        )
        self.assertEqual(
            self.client.post(
                "/business", headers=self.headers(), json=self.body
            ).json()["subject"],
            self.claims["sub"],
        )
        self.owns.return_value = False
        self.assertEqual(
            self.client.post(
                "/business", headers=self.headers(), json=self.body
            ).status_code,
            403,
        )
        self.config.mode = "local"
        self.assertEqual(
            TestClient(self.app).post("/business", json=self.body).status_code, 200
        )

    def test_ws_and_lease(self):
        url = f"wss://testserver/ws?server_id={self.server}"
        with self.client.websocket_connect(url, headers=self.headers()) as ws:
            self.assertEqual(ws.receive()["type"], "websocket.close")
        with self.assertRaises(WebSocketDisconnect), self.client.websocket_connect(url):
            pass
        self.owns.return_value = False
        with (
            self.assertRaises(WebSocketDisconnect),
            self.client.websocket_connect(url, headers=self.headers()),
        ):
            pass
        self.assertEqual(
            auth.owner(self.claims), auth.owner({**self.claims, "jti": str(uuid4())})
        )
        for key in ("sub", "sid", "instance_id", "frontend_id"):
            self.assertNotEqual(
                auth.owner(self.claims), auth.owner({**self.claims, key: str(uuid4())})
            )
