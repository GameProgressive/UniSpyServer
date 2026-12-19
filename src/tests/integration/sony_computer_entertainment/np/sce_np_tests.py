"""Binary NP wire tests including singleton login and two-peer notifications."""

import struct
import unittest
from unittest.mock import patch
from uuid import uuid4

import sqlalchemy as sa
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.protocols.sony_computer_entertainment import (
    SceNpSessions,
)
from backends.routers.home import app
from backends.routers.sony_computer_entertainment.np import COMMANDS as NP_COMMANDS
from core.contracts.gateway import Request, Response
from core.settings import runtime_options
from frontends.library.network.envelope import bind_sender
from frontends.tests.support.replay import dispatch
from tests.integration.support.protocol_helpers import commands_in_session

handle = commands_in_session("NP", NP_COMMANDS)


def _call(db: Session, connection: str, command: int, data: bytes = b"") -> Response:
    frame = struct.pack("<BHHQ", 0, command, len(data) + 13, 101) + data
    return handle(db, Request(method="TCP", connection_id=connection, body=frame))


class FramingTests(unittest.TestCase):
    def test_open_close_and_invalid_frame(self):
        with Session() as db:
            self.assertEqual(
                handle(db, Request(method="OPEN", connection_id="a")).body,
                struct.pack("<BHHQI", 3, 0, 17, 0, 15),
            )
            response = _call(db, "a", 1)
            self.assertTrue(response.close)
            self.assertEqual(response.body, struct.pack("<BHHQ", 1, 1, 13, 101))
            for frame in (
                bytes(2),
                struct.pack("<BHHQ", 0, 2, 40, 0),
                struct.pack("<BHHQ", 1, 2, 13, 0),
            ):
                self.assertTrue(
                    handle(
                        db, Request(method="TCP", connection_id="a", body=frame)
                    ).close
                )
            self.assertEqual(handle(db, Request(method="UDP", body=bytes(9))).body, b"")


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class DisconnectTests(unittest.TestCase):
    def test_disconnect_without_login_returns_http_success(self):
        client = TestClient(app)
        self.addCleanup(client.close)
        calls = []

        def post(path, envelope):
            calls.append(path)
            response = client.post(path, json=envelope)
            self.assertEqual(response.status_code, 200)
            return response.json()["result"]

        request = Request(
            method="CLOSE", connection_id=str(uuid4()), client_port=1024, server_port=31313
        )
        send = bind_sender(post, uuid4(), request.client_ip, request.client_port)
        self.assertEqual(dispatch("NP", request, send).deliveries, [])
        self.assertEqual(calls, ["/SCE/NP/DisconnectHandler"])


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class NPTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))
        self.add_user("Tester")

    def add_user(self, name: str):
        reply = _call(
            self.db,
            name,
            2,
            f"{name}\0pass\0{name}\0url\0{name}@example.test\0".encode(),
        )
        self.assertTrue(reply.close)
        self.assertEqual(reply.body[13:], b"\0")

    def login(self, name: str) -> int:
        reply = _call(self.db, name, 0, name.lower().encode() + b"\0pass\0\0")
        self.assertFalse(reply.close)
        self.assertTrue(reply.body[13:].startswith(b"\0" + name.encode() + b"\0url\0"))
        return struct.unpack_from("<q", reply.body, len(name) + 19)[0]

    def test_registration_login_and_expiry(self):
        self.assertEqual(
            _call(
                self.db,
                "b",
                2,
                b"Newman\0pass\0Newman\0url\0tester+alias@example.test\0",
            ).body[13:],
            b"\x0d",
        )
        self.assertEqual(
            _call(
                self.db, "b", 2, b"teSteR\0pass\0Newman\0url\0other@example.test\0"
            ).body[13:],
            b"\x0b",
        )
        self.assertEqual(_call(self.db, "b", 0, b"tester\0bad\0\0").body[13:], b"\x08")
        self.assertEqual(_call(self.db, "b", 0, b"tester\0").body[13:], b"\x01")
        uid = self.login("Tester")
        self.assertGreater(uid, 0)
        self.assertEqual(_call(self.db, "b", 0, b"tester\0pass\0\0").body[13:], b"\x06")
        self.db.execute(
            sa.update(SceNpSessions)
            .values({"expires_at": sa.func.now()})
            .where(SceNpSessions.user_id == sa.bindparam("p_uid"))
            .execution_options(synchronize_session=False),
            {"p_uid": uid},
        )
        self.assertEqual(self.login("Tester"), uid)

    def test_discovery_ticket(self):
        self.login("Tester")
        with patch.dict(
            runtime_options,
            UNISPY_NP_SEED_SERVERS="ABCD12345:2:99,ABCD12345:2:32,ABCD12345:4",
        ):
            self.assertEqual(
                _call(self.db, "Tester", 8, b"ABCD12345").body[13:],
                struct.pack("<xHHH", 2, 2, 4),
            )
            self.assertEqual(
                _call(self.db, "Tester", 9, b"ABCD12345\x02\0").body[13:],
                struct.pack("<xIII", 2, 32, 99),
            )
        ticket = _call(self.db, "Tester", 22, b"title\0\x03\0\0\0key").body[13:]
        self.assertEqual(ticket[:5], struct.pack("<xI", len(ticket) - 5))
        self.assertEqual(ticket[5:13], struct.pack(">II", 0x21010000, len(ticket) - 13))
        self.assertIn(b"\0\x08\0\x03key", ticket)
        self.assertEqual(ticket[-56:], bytes(56))
        self.assertEqual(
            _call(self.db, "Tester", 22, b"title\0\x01\0\0\0key").body[13:], b"\x01"
        )

    def test_friends_notifications_signaling_and_blocks(self):
        self.add_user("Other")
        uid = self.login("Tester")
        self.login("Other")
        offer = _call(self.db, "Tester", 4, b"Other\0")
        self.assertEqual(offer.deliveries[0].connection_id, "Other")
        self.assertEqual(offer.deliveries[0].body[13:], b"Tester\0")
        accepted = _call(self.db, "Other", 4, b"tester\0")
        self.assertEqual(accepted.body[14:17], b"\x02\x08\0")
        self.assertEqual(accepted.deliveries[0].body[13:], b"\x01Other\0")
        udp = Request(method="UDP", client_port=2345, body=struct.pack("<Bq", 1, uid))
        self.assertFalse(
            handle(self.db, udp.model_copy(update={"client_ip": "127.0.0.2"})).body
        )
        self.assertEqual(
            handle(self.db, udp).body, b"\0\0\x7f\0\0\x01" + struct.pack(">H", 2345)
        )
        self.assertEqual(
            _call(self.db, "Other", 21, b"Tester\0").body[13:],
            b"\0\x7f\0\0\x01" + struct.pack("<H", 2345),
        )
        offline = handle(self.db, Request(method="CLOSE", connection_id="Other"))
        self.assertEqual(offline.deliveries[0].body[1:3], b"\x0a\0")
        self.assertEqual(offline.deliveries[0].body[13], 0)
        self.assertEqual(offline.deliveries[0].body[22:], b"Other\0")
        repeated = handle(self.db, Request(method="CLOSE", connection_id="Other"))
        self.assertEqual(repeated.deliveries, [])
        self.assertIsNotNone(self.db.get(SceNpSessions, uid))
        self.login("Other")
        self.assertEqual(
            _call(self.db, "Tester", 5, b"Other\0").deliveries[0].body[1:3], b"\x09\0"
        )
        self.assertEqual(_call(self.db, "Tester", 6, b"Other\0").body[13:], b"\0")
        self.assertEqual(_call(self.db, "Other", 4, b"Tester\0").body[13:], b"\x13")
        self.assertEqual(_call(self.db, "Other", 21, b"Tester\0").body[13:], b"\x12")
        self.assertEqual(_call(self.db, "Tester", 7, b"Other\0").body[13:], b"\0")

    def test_stage_checks_and_maximum_ticket_size(self):
        before = _call(self.db, "unknown", 8, b"ABCD12345")
        self.assertTrue(before.close)
        self.assertEqual(before.body[13:], b"\x02")
        self.login("Tester")
        unsupported = _call(self.db, "Tester", 11)
        self.assertFalse(unsupported.close)
        self.assertEqual(unsupported.body[13:], b"\x15")
        huge = bytes(65510)
        ticket = _call(
            self.db, "Tester", 22, b"test\0" + struct.pack("<I", len(huge)) + huge
        )
        self.assertTrue(ticket.close)
        self.assertEqual(ticket.body[13:], b"\x03")
