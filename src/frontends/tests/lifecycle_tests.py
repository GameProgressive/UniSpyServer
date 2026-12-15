"""Regression tests for backend transactions and frontend lifecycle."""

import asyncio
import os
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from redis.exceptions import ConnectionError as RedisUnavailable
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from backends.library.abstractions.contracts import RequestBase
from backends.library.abstractions.handler_base import HandlerBase
from backends.library.networks.websocket_manager import WebsocketManager
from backends.routers import home
from backends.services import register
from frontends.gamespy.library.abstractions.server_launcher import ServiceBase
from frontends.gamespy.library.exceptions.general import UniSpyException


class WriteHandler(HandlerBase):
    def _data_operate(self):
        self._session.execute(text("INSERT INTO records VALUES (1)"))
        self._session.flush()


class LifecycleTests(unittest.TestCase):
    def write(self, fail):
        engine = create_engine("sqlite://")
        self.addCleanup(engine.dispose)
        with engine.begin() as connection:
            connection.execute(text("CREATE TABLE records (id INTEGER)"))
        handler = WriteHandler(RequestBase.model_construct())
        with patch(
            "backends.library.abstractions.handler_base.get_engine", return_value=engine
        ):
            if fail:
                with patch.object(handler, "_result_construct", side_effect=ValueError):
                    with self.assertRaises(ValueError):
                        handler.handle()
            else:
                handler.handle()
        with engine.connect() as connection:
            return connection.scalar(text("SELECT COUNT(*) FROM records"))

    def test_commit(self):
        self.assertEqual(self.write(False), 1)

    def test_rollback_on_result_failure(self):
        self.assertEqual(self.write(True), 0)

    def test_shared_id_has_distinct_leases(self):
        server = uuid4()
        self.assertNotEqual(
            register.lease_key(server, "Chat"),
            register.lease_key(server, "QueryReport"),
        )

    def test_heartbeat_failure_does_not_stop_scheduler(self):
        service = Mock()
        service._post_task.side_effect = [UniSpyException("offline"), None]
        ServiceBase._run_heartbeat(service)
        ServiceBase._run_heartbeat(service)
        self.assertEqual(service._post_task.call_count, 2)
        service._logger.warn.assert_called_once_with("offline")

    def test_old_websocket_disconnect(self):
        async def check():
            manager = WebsocketManager()
            old, new = Mock(), Mock()
            manager.connect(old, "chat")
            manager.connect(new, "chat")
            manager.disconnect(old, "chat")
            self.assertIs(manager.get_websocket("chat"), new)
            manager.disconnect(new, "chat")
            self.assertIsNone(manager.get_websocket("chat"))

        asyncio.run(check())

    @patch.object(home, "leases")
    @patch.object(home, "init_database")
    def test_readiness(self, db, redis):
        body = home.HealthRequest.model_validate(
            {
                "info": {
                    "server_id": "00000000-0000-4000-8000-000000000001",
                    "client_ip": "127.0.0.1",
                    "client_port": 8080,
                },
                "data": {},
            }
        )
        self.assertEqual(home.readiness(body), {"status": "ready"})
        redis.ping.side_effect = RedisUnavailable()
        self.assertEqual(getattr(home.readiness(body), "status_code"), 503)
        db.side_effect = OperationalError(None, None, Exception())
        self.assertEqual(getattr(home.readiness(body), "status_code"), 503)
        self.assertEqual(home.health(body), {"status": "ok"})


@unittest.skipUnless(
    os.getenv("UNISPY_TEST_POSTGRES") == "1",
    "Requires an isolated UniSpy PostgreSQL database",
)
class RegistrationIntegrationTests(unittest.TestCase):
    def test_subprofile_failure_rolls_back_user_and_profile(self):
        from types import SimpleNamespace

        from sqlalchemy import select
        from sqlalchemy.orm import Session

        from backends.library.database.pg_orm import Profiles, Users, get_engine
        from backends.protocols.gamespy.presence_search_player.handlers import (
            NewUserHandler,
        )

        nick = uuid4().hex[:14]
        email = f"{nick}@example.invalid"
        req = RequestBase.model_construct(
            info=SimpleNamespace(client_ip="127.0.0.1"),
            data=SimpleNamespace(
                email=email, password="fixture", nick=nick, namespace_id=0, product_id=1
            ),
        )
        with patch.object(
            NewUserHandler, "_create_subprofile", side_effect=RuntimeError("injected")
        ) as create:
            with self.assertRaisesRegex(RuntimeError, "injected"):
                NewUserHandler(req).handle()
            create.assert_called_once()
        with Session(get_engine()) as session:
            self.assertIsNone(session.scalar(select(Users).where(Users.email == email)))
            self.assertIsNone(
                session.scalar(select(Profiles).where(Profiles.nick == nick))
            )
