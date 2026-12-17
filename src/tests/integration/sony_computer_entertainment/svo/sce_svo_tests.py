"""Warhawk SVO header, bootstrap, login and logout tests."""

import unittest
from unittest.mock import patch
from xml.etree import ElementTree

import sqlalchemy as sa
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.protocols.sony_computer_entertainment import (
    SceSvoAccounts,
    SceSvoSessions,
)
from backends.protocols.sony_computer_entertainment.svo.handlers import SVOHandler
from backends.protocols.sony_computer_entertainment.svo.requests import SVORequest
from core.contracts.gateway import Request
from core.settings import runtime_options
from tests.integration.support.protocol_helpers import in_session

handle = in_session(SVOHandler, SVORequest)


MAC = {"x-svomac": "0123456789abcdef0123456789abcdef"}
PREFIX = "/WARHAWK_SVML/"


class SVOTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(
            patch.dict(
                runtime_options,
                UNISPY_SVO_DOMAIN="games.example.test",
                UNISPY_SVO_MOTD="A & B > C",
            )
        )

    def test_bootstrap(self):
        with Session() as db:
            self.assertEqual(handle(db, Request(method="GET", path="/")).status, 404)
            self.assertEqual(
                handle(db, Request(method="GET", path=PREFIX + "index.jsp")).status, 403
            )
            self.assertEqual(
                handle(
                    db, Request(method="GET", headers=MAC, path=PREFIX + "other.jsp")
                ).status,
                403,
            )
            out = handle(
                db,
                Request(
                    method="GET",
                    headers=MAC,
                    path=PREFIX + "index.jsp",
                    query="languageID=3",
                ),
            )
            self.assertEqual(out.status, 302)
            self.assertEqual(
                out.headers["x-svomac"], "e5715200f0f3ad96bef144761bbaa674"
            )
            self.assertEqual(
                out.headers["location"],
                "http://games.example.test:10060/WARHAWK_SVML/index1.jsp",
            )
            self.assertEqual(out.cookies, ["LangID=3; Path=/"])
            for path, expected in (
                ("index1.jsp", b"entryURI"),
                ("account/Account_Login.jsp", b"passWord"),
                ("ticker/TickerStr.jsp", b"A &amp; B &gt; C"),
            ):
                page = handle(
                    db, Request(method="GET", headers=MAC, path=PREFIX + path)
                )
                self.assertEqual(
                    page.headers["content-type"], "text/svml;charset=UTF-8"
                )
                self.assertEqual(ElementTree.fromstring(page.body).tag, "SVML")
                self.assertIn(expected, page.body)

    def test_bad_login(self):
        with Session() as db:
            for body, query in [
                (bytes(113), ""),
                (bytes(114), ""),
                (b"x" * 114, "sig=unsafe;"),
            ]:
                out = handle(
                    db,
                    Request(
                        method="POST",
                        headers=MAC,
                        path=PREFIX + "account/Account_Login_Submit.jsp",
                        query=query,
                        body=body,
                    ),
                )
                self.assertEqual(out.status, 403)

    @unittest.skipUnless(
        runtime_options.get("UNISPY_TEST_POSTGRES") == "1",
        "requires disposable PostgreSQL",
    )
    def test_login_and_logout(self):
        with Session(get_engine()) as db:
            for variant in ("Account", "SP"):
                login = handle(
                    db,
                    Request(
                        method="POST",
                        path=PREFIX + f"account/{variant}_Login_Submit.jsp",
                        headers=MAC,
                        query="sig=a+b&applicationID=23",
                        body=bytes(82) + b"!Demo_User".ljust(32, b"\0"),
                    ),
                )
                self.assertEqual(login.headers["content-type"], "text/xml")
                root = ElementTree.fromstring(login.body)
                if variant == "SP":
                    self.assertEqual(root.findtext("SP_Login/status/id"), "20600")
                self.assertEqual(len(login.cookies), 13)
                self.assertIn("AcctName=DemoUser; Path=/", login.cookies)
                self.assertIn(
                    f"AcctID={root.findtext('.//accountID')}; Path=/", login.cookies
                )
                self.assertIn(
                    "Sig=a+b" + ("==" if variant == "SP" else "") + "; Path=/",
                    login.cookies,
                )
                token = next(
                    item.split(";")[0]
                    for item in login.cookies
                    if item.startswith("AuthKey=")
                )
                self.assertEqual(len(token), 72)
                self.assertEqual(
                    db.scalar(sa.select(sa.func.count()).select_from(SceSvoSessions)), 1
                )
                out = handle(
                    db,
                    Request(
                        method="GET",
                        headers={**MAC, "cookie": token},
                        path=PREFIX + "account/Account_Logout.jsp",
                    ),
                )
                self.assertIn(b"ExitAll", out.body)
                self.assertEqual(
                    db.scalar(sa.select(sa.func.count()).select_from(SceSvoSessions)), 0
                )
            self.assertEqual(
                db.scalar(
                    sa.select(sa.func.count())
                    .select_from(SceSvoAccounts)
                    .where(SceSvoAccounts.app_id == sa.literal(23))
                ),
                1,
            )
