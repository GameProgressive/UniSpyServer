"""Exercise discovery and instance ownership against real PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest import TestCase, skipUnless
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, update
from sqlalchemy.orm import Session

from backends.library.database.common import FrontendInfo
from backends.library.database.engine import get_engine
from backends.routers.common.services import router
from backends.services import register
from core.settings import runtime_options


@skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1",
    "requires disposable PostgreSQL",
)
class RegistryTests(TestCase):
    def setUp(self):
        app = FastAPI()
        app.include_router(router)
        self.http = TestClient(app, client=("127.0.0.1", 4555))
        self.addCleanup(self.http.close)
        self.server, self.old, self.current = uuid4(), uuid4(), uuid4()
        self.body = {
            "server_id": str(self.server),
            "server_name": "Directory",
            "listening_address": "127.0.0.1",
            "listening_port": 1111,
        }
        self.info = {
            "server_id": str(self.server),
            "client_ip": "127.0.0.1",
            "client_port": 4555,
        }
        self.addCleanup(self.cleanup_registry)

    def cleanup_registry(self):
        with get_engine().begin() as db:
            db.execute(
                delete(FrontendInfo).where(FrontendInfo.server_id == self.server)
            )

    def expire(self):
        with get_engine().begin() as db:
            db.execute(
                update(FrontendInfo)
                .where(FrontendInfo.server_id == self.server)
                .values(
                    update_time=func.timezone("UTC", func.clock_timestamp())
                    - timedelta(seconds=register.LEASE_SECONDS + 1)
                )
            )

    def post(self, action, instance=None, **fields):
        params = {"instance": str(instance)} if instance is not None else {}
        path = f"/services/{action}" if action else "/"
        return self.http.post(
            path,
            json={
                "info": self.info,
                "data": dict(config={**self.body, **fields}, **params),
            },
        )

    def discover(self, path="/services", **params):
        resp = self.http.post(
            path,
            json={"info": self.info, "data": {"server_id": str(self.server), **params}},
        )
        self.assertEqual(resp.status_code, 200)
        return resp.json()

    def test_legacy_alias_filters_and_protocol_isolation(self):
        with Session(get_engine()) as session:
            register.init_registry(session)
        self.assertEqual(
            self.post("").json(), {"status": "online", "ttl": register.LEASE_SECONDS}
        )
        self.assertEqual(self.post("heartbeat").status_code, 200)
        for fields in ({"protocol": "dwc"}, {"server_name": "Other"}, {}):
            self.assertEqual(self.post("register", self.old, **fields).status_code, 409)
        self.assertEqual(len(self.discover()), 1)
        rows = self.discover("/services/gamespy/Directory", online=True)
        self.assertEqual(
            rows, self.discover(protocol="gamespy", server_name="Directory")
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["listening_port"], 1111)
        self.assertEqual(rows[0]["external_ip"], "127.0.0.1")
        self.assertEqual(rows[0]["listening_ip"], "127.0.0.1")
        self.assertNotIn("instance_id", rows[0])
        self.assertEqual(self.discover(protocol="dwc", online=True), [])
        self.assertEqual(
            self.http.post(
                "/services/gamespy/Directory",
                json={"info": self.info, "data": {"server_name": "Other"}},
            ).status_code,
            400,
        )

    def test_stale_heartbeat_and_unregister_after_expiry(self):
        self.assertEqual(self.post("heartbeat", self.old).status_code, 409)
        self.assertEqual(self.post("register", self.old).status_code, 200)
        self.assertEqual(
            self.post("register", self.current, listening_port=2222).status_code, 409
        )
        self.assertEqual(self.discover(online=True)[0]["listening_port"], 1111)
        self.expire()
        self.assertEqual(
            self.post("register", self.current, listening_port=2222).status_code, 200
        )
        before = self.discover()
        self.assertEqual(self.post("heartbeat", self.old).status_code, 409)
        self.assertEqual(self.post("unregister", self.old).json(), {"removed": False})
        self.assertEqual(self.discover(), before)
        self.expire()
        self.assertEqual(self.post("heartbeat", self.old).status_code, 409)
        self.assertEqual(self.discover(online=True), [])
        self.assertEqual(self.discover(online=False)[0]["listening_port"], 2222)
        self.assertEqual(
            self.post("heartbeat", self.current, listening_port=3333).status_code, 200
        )
        self.assertEqual(self.discover(online=True)[0]["listening_port"], 3333)
        self.expire()
        self.assertEqual(
            self.post("unregister", self.current).json(), {"removed": False}
        )
        self.assertEqual(self.post("heartbeat", self.current).status_code, 409)
        self.assertEqual(self.post("register", self.current).status_code, 200)
        self.assertEqual(
            self.post("unregister", self.current).json(), {"removed": True}
        )
        self.assertEqual(
            self.post("unregister", self.current).json(), {"removed": False}
        )
        self.assertEqual(self.post("heartbeat", self.current).status_code, 409)
        self.assertEqual(self.discover(online=True), [])

    def test_migrated_owner_is_offline_until_first_heartbeat(self):
        self.assertEqual(self.post("register", self.old).status_code, 200)
        with get_engine().begin() as db:
            db.execute(
                update(FrontendInfo)
                .where(FrontendInfo.server_id == self.server)
                .values(instance_id=None)
            )
        self.assertEqual(self.discover(online=True), [])
        self.assertEqual(self.post("heartbeat", self.current).status_code, 200)
        self.assertEqual(self.post("heartbeat", self.old).status_code, 409)
        self.assertEqual(len(self.discover(online=True)), 1)

    def test_concurrent_first_registration(self):
        barrier = Barrier(2, timeout=5)

        def claim(instance, name):
            barrier.wait()
            return self.post("register", instance, server_name=name).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            one = pool.submit(claim, self.old, "Chat")
            two = pool.submit(claim, self.current, "QueryReport")
            self.assertCountEqual(
                [one.result(timeout=5), two.result(timeout=5)], [200, 409]
            )
        self.assertEqual(len(self.discover(online=True)), 1)

    def test_expired_route_cannot_displace_another_service(self):
        self.assertEqual(self.post("register", self.old).status_code, 200)
        self.expire()
        self.assertEqual(
            self.post("register", self.current, server_name="Other").status_code, 200
        )
        self.assertEqual(self.post("heartbeat", self.old).status_code, 409)
        self.assertEqual(
            [row["server_name"] for row in self.discover(online=True)], ["Other"]
        )
