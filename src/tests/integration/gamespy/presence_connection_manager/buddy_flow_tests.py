"""In-process GP packets through the router and isolated ORM transactions."""

import hashlib
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch
from urllib.parse import urlsplit

import sqlalchemy as sa
from fastapi.routing import APIRoute
from sqlalchemy import event
from sqlalchemy.dialects.postgresql import INET, JSONB
from sqlalchemy.orm import Session

from backends.library.database.gamespy import (
    Blacklist,
    Friendlist,
    FriendRequest,
    Profiles,
    SubProfiles,
    Users,
)
from backends.library.database.partner_auth import PartnerAccount
from backends.library.database.protocols.gamespy import GamespyLoginTickets
from backends.protocols.gamespy.presence_connection_manager import tickets
from backends.routers.gamespy.presence_connection_manager import router
from core.configs import CONFIG
from core.contracts.presence_connection_manager.enums import LoginType
from core.settings import runtime_options
from frontends.gamespy.protocols.presence_connection_manager.applications.client import (
    Client,
)
from frontends.tests.gamespy.presence_connection_manager.mock_objects import (
    create_client,
)
from frontends.verification.login import generate_proof


def save_ticket(ticket, profile_id, session):
    # SQLite does not support PostgreSQL timestamp + interval.
    session.add(
        GamespyLoginTickets(
            ticket_hash=tickets.key(ticket),
            profile_id=profile_id,
            expires_at=datetime.now() + timedelta(hours=1),
        )
    )


class BuddyFlowTests(unittest.TestCase):
    def setUp(self):
        engine = sa.create_engine(
            "sqlite://", execution_options={"schema_translate_map": {"gamespy": None}}
        )
        self.engine = engine
        self.addCleanup(engine.dispose)

        @event.listens_for(engine, "connect")
        def register_clock(conn, record):
            conn.create_function(
                "clock_timestamp", 0, lambda: datetime.now().isoformat(" ")
            )

        # Copy only columns, leaving production metadata and PostgreSQL defaults alone.
        meta = sa.MetaData()
        for model in [
            Users,
            Profiles,
            SubProfiles,
            FriendRequest,
            Friendlist,
            Blacklist,
            PartnerAccount,
            GamespyLoginTickets,
        ]:
            table = sa.inspect(model).local_table
            sa.Table(
                table.name,
                meta,
                *(
                    sa.Column(
                        col.name,
                        (
                            sa.JSON
                            if isinstance(col.type, JSONB)
                            else sa.String if isinstance(col.type, INET) else col.type
                        ),
                        primary_key=col.primary_key,
                    )
                    for col in table.columns
                ),
            )
        meta.create_all(engine)
        self.enterContext(
            patch(
                "backends.library.abstractions.handler_base.get_engine",
                return_value=engine,
            )
        )
        self.enterContext(patch.object(tickets, "save", save_ticket))
        self.enterContext(patch.dict(runtime_options, UNISPY_GPCM_SIGNING_KEY=""))
        self.enterContext(patch.object(Client, "client_pool", {}))
        self.enterContext(patch.object(CONFIG.unittest, "is_raise_except", True))
        self.enterContext(
            patch(
                "frontends.library.abstractions.handler.backend.post_json",
                side_effect=self.post,
            )
        )
        self.clients = [create_client() for _ in range(3)]
        self.received: list[list[bytes]] = [[], [], []]
        for i, client in enumerate(self.clients):
            Client.client_pool[str(i)] = client
            self.enterContext(
                patch.object(
                    client.connection, "send", side_effect=self.received[i].append
                )
            )
            self.packet(
                i,
                rf"\newuser\\email\gp{i}@example.org\nick\gp{i}\pass\secret\uniquenick\gp{i}\productid\1\gamename\demo\namespaceid\17\id\9",
            )
            self.assertIn(rf"\profileid\{i + 1}\id\9".encode(), self.received[i][-1])
            self.login(i)
        self.clear()

    def post(self, url, json):
        route = next(
            r
            for r in router.routes
            if isinstance(r, APIRoute) and r.path == urlsplit(url).path
        )
        endpoint = route.endpoint
        req = endpoint.__annotations__["request"].model_validate(json)
        response = endpoint(req)
        self.assertIsInstance(response, endpoint.__annotations__["return"])
        return 200, response.model_dump(mode="json")

    def clear(self):
        for inbox in self.received:
            inbox.clear()

    def packet(self, i, text):
        self.clients[i].on_received((text + "\\final\\").encode())

    def login(self, i):
        self.enterContext(
            patch(
                "frontends.verification.local.credential",
                return_value=hashlib.md5(b"secret").hexdigest(),
            )
        )
        info = self.clients[i].info
        proof = generate_proof(
            f"gp{i}",
            LoginType.UNIQUENICK_NAMESPACE_ID,
            0,
            "hello",
            info.server_challenge,
            hashlib.md5(b"secret").hexdigest(),
        )
        self.packet(
            i,
            rf"\login\\challenge\hello\uniquenick\gp{i}\response\{proof}\port\0\productid\1\gamename\demo\namespaceid\17\sdkrevision\15\id\1",
        )
        self.assertTrue(info.proof_verified)
        self.assertEqual(info.subprofile_id, i + 1)

    def test_three_users(self):
        a, b, c = self.received
        self.packet(0, r"\addbuddy\\sesskey\1\newprofileid\2\reason\hello")
        self.assertFalse(a or c)
        self.assertIn(b"\\bm\\2\\f\\1", b[-1])
        sig = b[-1].split(b"|signed|")[1].split(b"\\")[0].decode()
        self.assertEqual(len(sig), 32)
        self.packet(1, rf"\authadd\\sesskey\2\fromprofileid\1\sig\{sig}")
        self.assertIn(b"\\bm\\4\\f\\2", a[0])
        self.assertFalse(c)
        self.packet(0, r"\status\1\sesskey\1\statstring\Playing\locstring\test")
        self.assertIn(b"|s|1|ss|Playing", b[-1])
        self.packet(0, r"\bm\1\sesskey\1\t\2\msg\hello")
        self.assertIn(b"hello", b[-1])
        self.packet(1, r"\addblock\\sesskey\2\profileid\1")
        self.clear()
        self.packet(0, r"\bm\1\sesskey\1\t\2\msg\blocked")
        self.assertFalse(b or c)
        self.packet(1, r"\removeblock\\sesskey\2\profileid\1")
        self.packet(0, r"\bm\1\sesskey\1\t\2\msg\resumed")
        self.assertIn(b"resumed", b[-1])
        self.packet(1, r"\logout\\sesskey\2")
        self.assertIn(b"|s|0", a[-1])
        self.packet(0, r"\bm\1\sesskey\1\t\2\msg\offline")
        self.assertIn(b"\\err\\2307", a[-1])
        self.clear()
        self.login(1)
        self.assertIn(b"\\bdy\\1\\list\\1", b"".join(b))
        self.assertIn(b"|s|1|ss|Playing", b"".join(b))
        self.assertIn(b"|s|1|ss|Online", a[-1])
        self.assertFalse(c)

    def test_offline_request(self):
        self.clients[1].on_disconnected()
        self.packet(0, r"\addbuddy\\sesskey\1\newprofileid\2\reason\later")
        self.assertFalse(any(self.received))
        self.login(1)
        self.assertIn(b"later|signed|", b"".join(self.received[1]))
        with Session(self.engine) as session:
            self.assertEqual(session.query(FriendRequest).count(), 1)

    def test_acceptance_requires_authenticated_recipient_and_current_signature(self):
        from core.contracts.presence_search_player.exceptions import GPAddBuddyException

        self.packet(0, r"\addbuddy\\sesskey\1\newprofileid\2\reason\hello")
        sig = self.received[1][-1].split(b"|signed|")[1].split(b"\\")[0].decode()
        with self.assertRaises(GPAddBuddyException):
            self.packet(2, rf"\authadd\\sesskey\3\fromprofileid\1\sig\{sig}")
        with self.assertRaises(ValueError):
            self.packet(2, rf"\authadd\\sesskey\2\fromprofileid\1\sig\{sig}")
        with self.assertRaises(GPAddBuddyException):
            self.packet(1, r"\authadd\\sesskey\2\fromprofileid\1\sig\invalid")
        with Session(self.engine) as session:
            self.assertEqual(session.query(Friendlist).count(), 0)
            self.assertEqual(session.query(FriendRequest).count(), 1)
        self.packet(1, rf"\authadd\\sesskey\2\fromprofileid\1\sig\{sig}")
        with self.assertRaises(GPAddBuddyException):
            self.packet(1, rf"\authadd\\sesskey\2\fromprofileid\1\sig\{sig}")
        with Session(self.engine) as session:
            self.assertEqual(session.query(Friendlist).count(), 2)
            self.assertEqual(session.query(FriendRequest).count(), 0)

    def test_duplicate_blocks_and_pending_request(self):
        self.packet(0, r"\addbuddy\\sesskey\1\newprofileid\2\reason\hello")
        self.packet(1, r"\addblock\\sesskey\2\profileid\1")
        self.packet(1, r"\addblock\\sesskey\2\profileid\1")
        self.assertIn(b"\\err\\4609", self.received[1][-1])
        self.packet(1, r"\logout\\sesskey\2")
        self.clear()
        self.login(1)
        self.assertIn(b"\\blk\\1\\list\\1", b"".join(self.received[1]))
        self.assertNotIn(b"|signed|", b"".join(self.received[1]))
        self.packet(1, r"\removeblock\\sesskey\2\profileid\1")
        self.packet(1, r"\removeblock\\sesskey\2\profileid\1\id\19")
        self.assertIn(b"\\err\\4865\\id\\19", self.received[1][-1])

    def test_broker_failure_rolls_back_and_success_is_not_echoed(self):
        from backends.library.networks.postgres_broker import PostgresBroker
        from frontends.gamespy.protocols.presence_connection_manager.applications.notifications_auth import (
            verified,
        )

        with (
            patch.dict(runtime_options, UNISPY_GPCM_SIGNING_KEY="x" * 32),
            patch.object(PostgresBroker, "publish_in") as publish,
        ):
            publish.side_effect = RuntimeError("publish failed")
            with self.assertRaises(RuntimeError):
                self.packet(0, r"\addbuddy\\sesskey\1\newprofileid\2\reason\rollback")
            with Session(self.engine) as session:
                self.assertEqual(session.query(FriendRequest).count(), 0)
            publish.side_effect = None
            self.packet(0, r"\addbuddy\\sesskey\1\newprofileid\2\reason\retry")
            self.assertFalse(any(self.received))
            envelope = publish.call_args.args[2]
            with self.assertRaises(ValueError):
                verified(envelope + " ")
            Client.deliver(verified(envelope))
            self.assertIn(b"retry|signed|", self.received[1][-1])
            self.assertFalse(self.received[0] or self.received[2])

    def test_existing_email_requires_matching_password(self):
        from core.contracts.presence_search_player.exceptions import (
            GPNewUserBadPasswordException,
        )

        with self.assertRaises(GPNewUserBadPasswordException):
            self.packet(
                2,
                r"\newuser\\email\gp0@example.org\nick\another\pass\wrong\uniquenick\another\productid\1\gamename\demo\namespaceid\17\id\9",
            )
        with Session(self.engine) as session:
            self.assertEqual(session.query(Profiles).count(), 3)


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class BuddyBrokerTests(unittest.TestCase):
    def test_signed_presence_delivery_after_commit(self):
        import secrets
        from time import time

        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        from backends.library.database.engine import get_engine
        from backends.protocols.gamespy.presence_connection_manager.notifications import (
            publish,
        )
        from core.contracts.presence_connection_manager.social import (
            BuddyEvent,
            BuddyEventsResult,
        )
        from frontends.gamespy.protocols.presence_connection_manager.applications.notifications_auth import (
            authorization,
            verified,
        )

        self.enterContext(
            patch.dict(runtime_options, UNISPY_GPCM_SIGNING_KEY=secrets.token_hex(32))
        )
        app = FastAPI()
        app.include_router(router)
        client = self.enterContext(TestClient(app))
        with client.websocket_connect(
            "/GameSpy/PresenceConnectionManager/presence",
            headers={"Authorization": authorization()},
        ) as ws:
            event = BuddyEvent(
                operation_id=1,
                kind=2,
                sender_id=1,
                recipients=[2],
                namespace=17,
                timestamp=int(time()),
                message="committed",
                status={},
            )
            with Session(get_engine()) as session:
                publish(
                    BuddyEventsResult(
                        operation_id=1,
                        events=[event.model_copy(update={"message": "rolled back"})],
                    ),
                    session,
                )
                session.rollback()
                publish(BuddyEventsResult(operation_id=1, events=[event]), session)
                session.commit()
            self.assertEqual(verified(ws.receive_text()), event)
