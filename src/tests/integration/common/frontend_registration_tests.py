"""Two frontend listeners using the same template against one registry."""

import logging
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import delete

from backends.library.database.common import FrontendInfo
from backends.library.database.engine import get_engine
from backends.routers.common.services import router
from core.listener import LogWriter, ServerConfig
from core.settings import runtime_options
from frontends.library.abstractions.client import ClientBase
from frontends.library.abstractions.server_launcher import ServiceBase
from frontends.library.network.tcp_handler import TcpService


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class FrontendRegistrationTests(unittest.TestCase):
    def test_duplicate_configured_id(self):
        app = FastAPI()
        app.include_router(router)
        http = self.enterContext(TestClient(app, client=("127.0.0.1", 4555)))
        template = ServerConfig(
            server_name="Directory",
            server_id=uuid4(),
            listening_address="127.0.0.1",
            listening_port=0,
        )
        self.enterContext(
            patch(
                "core.log_manager.LogManager.create",
                return_value=LogWriter(logging.getLogger()),
            )
        )

        def listener():
            service = ServiceBase(template, ClientBase, TcpService)
            self.addCleanup(service.stop)
            return service._registration()

        first, second = listener(), listener()
        ids = [body["info"]["server_id"] for body in (first, second)]
        self.assertEqual(ids, [str(template.server_id)] * 2)

        def cleanup():
            with get_engine().begin() as db:
                db.execute(delete(FrontendInfo).where(FrontendInfo.server_id.in_(ids)))

        self.addCleanup(cleanup)

        def post(action, body):
            return http.post("/services/" + action, json=body)

        self.assertEqual(post("register", first).status_code, 200)
        self.assertEqual(post("register", second).status_code, 409)
        self.assertEqual(post("heartbeat", second).status_code, 409)
        self.assertFalse(post("unregister", second).json()["removed"])
        self.assertEqual(post("heartbeat", first).status_code, 200)
        self.assertTrue(post("unregister", first).json()["removed"])
        self.assertEqual(post("register", second).status_code, 200)
        self.assertEqual(post("heartbeat", first).status_code, 409)
        self.assertEqual(post("heartbeat", second).status_code, 200)
