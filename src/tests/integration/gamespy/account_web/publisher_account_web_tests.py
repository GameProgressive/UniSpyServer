"""Account recovery requests never return, queue or send a password."""

import unittest
from unittest.mock import patch
from urllib.parse import urlencode
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.pg_orm import Users, get_engine
from backends.library.database.protocols.gamespy import (
    GamespyAccountWebPages,
    GamespyAccountWebQueue,
)
from backends.protocols.gamespy.account_web.handlers import AccountWebHandler
from backends.protocols.gamespy.account_web.requests import AccountWebRequest
from core.contracts.gateway import Request
from core.settings import runtime_options
from tests.integration.support.protocol_helpers import in_session

handle = in_session(AccountWebHandler, AccountWebRequest)


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "disposable PostgreSQL only"
)
class AccountWebTests(unittest.TestCase):
    def setUp(self):
        self.db = Session(get_engine())
        self.addCleanup(self.db.close)
        self.user = Users(email=uuid4().hex + "@example.test", password=uuid4().hex)
        self.db.add(self.user)
        self.db.flush()
        env = patch.dict(
            runtime_options,
            UNISPY_ACCOUNT_WEB_MAX_REQUESTS_PER_SEC_PER_IP="0",
            UNISPY_ACCOUNT_WEB_REMINDER_COOLDOWN_SECS="300",
        )
        env.start()
        self.addCleanup(env.stop)

    def post(self, email: str):
        return handle(
            self.db,
            Request(
                method="POST",
                path="/lostpassword.aspx",
                headers={"content-type": "application/x-www-form-urlencoded"},
                body=urlencode({"_ctl0:PageBody:_ctl0:emailTextBox": email}).encode(),
            ),
        )

    def test_queue_and_cooldown(self):
        result = self.post(self.user.email)
        self.assertEqual(result.status, 200)
        self.assertNotIn(self.user.password.encode(), result.body)
        self.assertEqual(result.body, self.post("missing@example.test").body)
        self.assertEqual(self.post(self.user.email).status, 429)
        rows = self.db.execute(
            sa.select(
                GamespyAccountWebQueue.request_id,
                GamespyAccountWebQueue.user_id,
                GamespyAccountWebQueue.requested_at,
            )
            .select_from(GamespyAccountWebQueue)
            .where(GamespyAccountWebQueue.user_id == sa.bindparam("uid")),
            {"uid": self.user.id},
        ).all()
        self.assertEqual(len(rows), 1)
        self.assertEqual(
            set(rows[0]._mapping), {"request_id", "user_id", "requested_at"}
        )

    def test_legacy_page_and_limits(self):
        req = Request(
            method="GET",
            path="/support/reqemail.asp",
            query=urlencode({"email": self.user.email}),
        )
        self.assertEqual(
            handle(self.db, req.model_copy(update={"method": "HEAD"})).status, 307
        )
        self.assertEqual(handle(self.db, req).status, 303)
        self.assertEqual(self.post(self.user.email).status, 429)
        with patch.dict(
            runtime_options, UNISPY_ACCOUNT_WEB_MAX_REQUESTS_PER_SEC_PER_IP="1"
        ):
            self.assertEqual(self.post("missing@example.test").status, 200)
            self.assertEqual(self.post("second@example.test").status, 429)

    def test_operator_assets_and_unsupported_requests(self):
        self.db.execute(
            pg.insert(GamespyAccountWebPages)
            .values(
                {
                    "path": "login-gamespy/_omniture/s_code.js",
                    "body": sa.bindparam("p_data"),
                }
            )
            .execution_options(dml_strategy="orm"),
            {"p_data": b"// sample"},
        )
        req = Request(method="GET", path="/_omniture/s_code.js")
        self.assertEqual(handle(self.db, req).body, b"// sample")
        self.assertEqual(
            handle(self.db, Request(method="POST", path="/lostpassword.aspx")).status,
            415,
        )
        self.assertEqual(
            handle(
                self.db,
                Request(method="POST", path="/lostpassword.aspx", body=bytes(16385)),
            ).status,
            413,
        )
        self.assertEqual(
            handle(self.db, Request(method="GET", path="/user")).status, 404
        )
