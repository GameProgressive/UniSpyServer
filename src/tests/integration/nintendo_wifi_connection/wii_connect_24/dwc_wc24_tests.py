"""Wii mail and download integration tests against disposable PostgreSQL."""

import base64
import json
import unittest
from typing import Literal
from unittest.mock import patch
from urllib.parse import urlencode

import sqlalchemy as sa
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.protocols.nintendo_wifi_connection import DwcWc24Accounts
from backends.protocols.nintendo_wifi_connection.wii_connect_24.handlers import (
    WiiConnect24Handler,
)
from backends.protocols.nintendo_wifi_connection.wii_connect_24.requests import (
    WiiConnect24Request,
)
from core.contracts.nintendo_wifi_connection.http import Request
from core.settings import runtime_options
from tests.integration.support.protocol_helpers import in_session

handle = in_session(WiiConnect24Handler, WiiConnect24Request)


SENDER = "w1234567890123456"
RECIPIENT = "w0000000000000002"


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class WiiConnectTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))
        self.enterContext(
            patch.dict(
                runtime_options,
                UNISPY_WIICONNECT24_HASH_KEY="temporary",
                UNISPY_WIICONNECT24_INTERNAL_TOKEN="test",
                UNISPY_WIICONNECT24_MAIL_INTERVAL_MINUTES="10",
            )
        )

    def cgi(self, action, **fields):
        return handle(
            self.db,
            Request(
                method="POST",
                path=f"/cgi-bin/{action}.cgi",
                body=urlencode(fields).encode(),
            ),
        )

    def account(self, user):
        return dict(
            row.split("=", 1)
            for row in self.cgi("account", mlid=user).body.decode().splitlines()
        )

    def admin(
        self, resource, method: Literal["GET", "POST", "DELETE"] = "POST", /, **data
    ):
        return handle(
            self.db,
            Request(
                method=method,
                path="/internal/wiiconnect24/" + resource,
                headers={"authorization": "Bearer test"},
                body=json.dumps(data).encode(),
            ),
        )

    def test_registration_and_rust_mail_check_vector(self):
        self.assertEqual(self.account("bad")["cd"], "610")
        sender = self.account(SENDER)
        self.assertEqual(self.account(SENDER)["cd"], "211")
        reply = self.cgi("check", mlchkid=sender["mlchkid"], chlng="challenge")
        self.assertIn(b"res=181a52f967870195ee06c8017f82b4a265de492d\n", reply.body)
        self.assertEqual(reply.headers["x-wii-mail-check-span"], "10")
        self.assertIn(
            b"cd=321", self.cgi("check", mlchkid="invalid", chlng="challenge").body
        )
        self.assertIn(b"cd=341", self.cgi("receive", mlid=SENDER, passwd="wrong").body)
        self.assertEqual(
            json.loads(self.admin("accounts", "GET").body), {"mlids": [SENDER]}
        )
        self.assertNotEqual(
            sender["passwd"],
            self.db.scalar(
                sa.select(DwcWc24Accounts.account_grant)
                .select_from(DwcWc24Accounts)
                .where(DwcWc24Accounts.mlid == sa.bindparam("id")),
                {"id": SENDER},
            ),
        )

    def test_multipart_delivery_replay_and_acknowledgment(self):
        auth = self.account(SENDER)
        recipient = self.account(RECIPIENT)
        params = {"mlid": RECIPIENT, "passwd": recipient["passwd"]}
        msg = f"From: {SENDER}@wii.com\r\nTo: {RECIPIENT}@wii.com\r\nMessage-Id: <status>\r\n\r\nHello".encode()

        def send(body):
            form = b""
            for name, data in (
                ("mlid", f"mlid={SENDER}\r\npasswd={auth['passwd']}".encode()),
                ("m7", body),
            ):
                form += (
                    f'--wii\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n'.encode()
                    + data
                    + b"\r\n"
                )
            return handle(
                self.db,
                Request(
                    method="POST",
                    path="/cgi-bin/send.cgi",
                    headers={"content-type": "multipart/form-data; boundary=wii"},
                    body=form + b"--wii--\r\n",
                ),
            ).body

        self.assertIn(b"cd7=330", send(b"From: bogus\r\n" + msg))
        self.assertIn(b"mailnum=1\ncd7=100", send(msg))
        self.assertIn(b"mailnum=0", send(msg))
        self.assertNotIn(
            b"mail.flag=" + b"0" * 33,
            self.cgi("check", mlchkid=recipient["mlchkid"], chlng="q").body,
        )
        self.assertIn(b"mailnum=0", self.cgi("receive", maxsize=3, **params).body)
        self.assertIn(b"deletenum=0", self.cgi("delete", delnum=5, **params).body)
        self.assertIn(msg, self.cgi("receive", **params).body)
        self.assertEqual(
            self.admin(
                "mail",
                sender_mlid="operator",
                recipient_mlid=RECIPIENT,
                body_base64=base64.b64encode(b"\xff\x00\xfe").decode(),
            ).status,
            204,
        )
        replay = self.cgi("receive", **params)
        self.assertIn(msg, replay.body)
        self.assertIn(b"allnum=2", replay.body)
        self.assertNotIn(b"\xff", replay.body)
        self.assertIn(b"deletenum=1", self.cgi("delete", delnum=64, **params).body)
        self.assertIn(b"\xff\x00\xfe", self.cgi("receive", **params).body)

    def test_content_validation_cache_and_task_lifecycle(self):
        self.assertEqual(
            handle(
                self.db,
                Request(method="POST", path="/internal/wiiconnect24/download-content"),
            ).status,
            401,
        )
        self.assertEqual(
            self.admin("download-content", key="../bad", body_base64="AP8=").status, 400
        )
        self.assertEqual(
            self.admin(
                "download-content", key="region/file", body_base64="AP8="
            ).status,
            204,
        )
        file = handle(self.db, Request(method="GET", path="/download/region/file"))
        self.assertEqual(file.body, b"\x00\xff")
        for name, value in [
            ("if-none-match", file.headers["etag"]),
            ("if-modified-since", file.headers["last-modified"]),
        ]:
            self.assertEqual(
                handle(
                    self.db,
                    Request(
                        method="GET", path="/content/region/file", headers={name: value}
                    ),
                ).status,
                304,
            )
        task = {"task_id": "a", "content_key": "region/file"}
        self.assertEqual(
            self.admin("download-tasks", interval_minutes=1, **task).status, 400
        )
        self.assertEqual(
            self.admin("download-tasks", owner_mlid=SENDER, **task).status, 404
        )
        self.assertEqual(self.admin("download-tasks", **task).status, 204)
        self.assertEqual(
            json.loads(self.admin("download-tasks", "GET").body)[0]["priority"], 192
        )
        self.assertEqual(
            self.admin("download-content", "DELETE", key="region/file").status, 204
        )
        self.assertEqual(json.loads(self.admin("download-tasks", "GET").body), [])
