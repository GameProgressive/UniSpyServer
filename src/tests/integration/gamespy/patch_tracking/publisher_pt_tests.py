"""PT SDK compatibility and usage classification."""

import unittest
from urllib.parse import urlencode

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.gamespy import Users
from backends.library.database.protocols.gamespy import (
    GamespyPtCurrentVersions,
    GamespyPtFileMirrors,
    GamespyPtFiles,
    GamespyPtPatchRoutes,
    GamespyPtProducts,
    GamespyPtSubscriptions,
    GamespyPtUsageEvents,
    GamespyPtUsageHourly,
    GamespyPtVersions,
)
from backends.protocols.gamespy.patch_tracking.handlers import PTHandler
from backends.protocols.gamespy.patch_tracking.requests import PTRequest
from core.contracts.gateway import Request
from core.settings import runtime_options
from frontends.gamespy.protocols.patch_tracking.contracts import wire as pt
from tests.integration.support.protocol_helpers import in_session

run_pt = in_session(PTHandler, PTRequest)


class CookieTests(unittest.TestCase):
    def test_legacy_vectors(self):
        for value, expected in [
            (0, -239),
            (61, 387),
            (82, 517),
            (40935, 245639),
            (-1, None),
            (2**63 - 1, None),
        ]:
            self.assertEqual(pt._cookie(value), expected)


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "disposable PostgreSQL"
)
class PTTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))

    def get(self, path="/motd/vercheck.asp", **params):
        return run_pt(
            self.db, Request(method="GET", path=path, query=urlencode(params))
        )

    def test_version_and_usage(self):
        self.db.execute(
            pg.insert(GamespyPtCurrentVersions)
            .values(
                [
                    {
                        "product_id": 1,
                        "distribution_id": 0,
                        "any_distribution": sa.true(),
                        "version_unique_id": "2",
                    },
                    {
                        "product_id": 1,
                        "distribution_id": 3,
                        "any_distribution": sa.false(),
                        "version_unique_id": "3",
                    },
                ]
            )
            .execution_options(dml_strategy="orm")
        )
        self.db.execute(
            pg.insert(GamespyPtPatchRoutes)
            .values(
                [
                    {
                        "product_id": 1,
                        "distribution_id": 0,
                        "any_distribution": sa.true(),
                        "start_version": "",
                        "any_start_version": sa.true(),
                        "end_version": "2",
                        "mandatory": sa.false(),
                        "file_id": 4,
                        "download_url": sa.null(),
                    },
                    {
                        "product_id": 1,
                        "distribution_id": 3,
                        "any_distribution": sa.false(),
                        "start_version": "",
                        "any_start_version": sa.true(),
                        "end_version": "3",
                        "mandatory": sa.false(),
                        "file_id": 5,
                        "download_url": sa.null(),
                    },
                    {
                        "product_id": 1,
                        "distribution_id": 0,
                        "any_distribution": sa.true(),
                        "start_version": "1",
                        "any_start_version": sa.false(),
                        "end_version": "3",
                        "mandatory": sa.true(),
                        "file_id": 6,
                        "download_url": "https://example.invalid/p",
                    },
                ]
            )
            .execution_options(dml_strategy="orm")
        )
        self.db.execute(
            pg.insert(GamespyPtVersions)
            .values(
                {
                    "product_id": 1,
                    "version_unique_id": "3",
                    "display_name": "Third",
                }
            )
            .execution_options(dml_strategy="orm")
        )
        self.assertEqual(
            self.get(productid=1, versionuniqueid="1", distid=3).body,
            b"\\newver\\1\\lockout\\1\\fpfileid\\6\\newvername\\Third\\dlurl\\https://example.invalid/p\\final\\",
        )
        self.assertIn(b"\\fpfileid\\4", self.get(productid=1, versionuniqueid="1").body)
        self.assertEqual(
            self.db.scalar(
                sa.select(sa.func.count()).select_from(GamespyPtUsageEvents)
            ),
            0,
        )
        params = {
            "productid": 1,
            "versionuniqueid": "3",
            "distid": 3,
            "uniqueid": " install ",
            "gamename": "Title",
        }
        self.assertEqual(self.get(**params).body, b"\\newver\\0\\final\\")
        self.assertEqual(self.get("/motd/motd.asp", **params).body, b"")
        self.get("/motd/motd.asp", **{**params, "versionuniqueid": "4"})
        self.get("/motd/motd.asp", productid=1, versionuniqueid="3")
        self.assertEqual(
            self.db.scalars(
                sa.select(GamespyPtUsageEvents.event_kind)
                .select_from(GamespyPtUsageEvents)
                .order_by(GamespyPtUsageEvents.event_id)
            ).all(),
            ["install", "use", "upgrade", "use"],
        )
        totals = self.db.execute(
            sa.select(
                sa.func.sum(GamespyPtUsageHourly.installs),
                sa.func.sum(GamespyPtUsageHourly.upgrades),
                sa.func.sum(GamespyPtUsageHourly.uses),
            ).select_from(GamespyPtUsageHourly)
        ).one()
        self.assertEqual(tuple(totals), (1, 1, 4))
        self.assertEqual(
            self.db.scalar(
                sa.select(GamespyPtProducts.gamename)
                .select_from(GamespyPtProducts)
                .where(GamespyPtProducts.product_id == sa.literal(1))
            ),
            "title",
        )
        self.db.execute(
            sa.update(GamespyPtVersions)
            .values({"internal": sa.true()})
            .where(GamespyPtVersions.version_unique_id == sa.literal("1"))
            .execution_options(synchronize_session=False)
        )
        self.assertEqual(
            self.get(productid=1, versionuniqueid="1").body, b"\\newver\\0\\final\\"
        )

    def test_file_lookup(self):
        path = "/dlfileraw.asp"
        self.db.execute(
            pg.insert(GamespyPtFiles)
            .values(
                [
                    {
                        "file_id": 4,
                        "gamename": "",
                        "description": "Any",
                        "size": "5 KB",
                    },
                    {
                        "file_id": 4,
                        "gamename": "sample",
                        "description": "Sample",
                        "size": "6 KB",
                    },
                ]
            )
            .execution_options(dml_strategy="orm")
        )
        self.db.execute(
            pg.insert(GamespyPtFileMirrors)
            .values(
                [
                    {
                        "file_id": 4,
                        "gamename": "sample",
                        "display_order": 2,
                        "name": "B",
                        "url": "https://b.invalid",
                    },
                    {
                        "file_id": 4,
                        "gamename": "sample",
                        "display_order": 1,
                        "name": "A",
                        "url": "https://a.invalid",
                    },
                ]
            )
            .execution_options(dml_strategy="orm")
        )
        self.assertEqual(
            self.get(path, file=4, gamename=" SAMPLE ").body,
            b"Sample\r\n6 KB\r\nA\thttps://a.invalid\r\nB\thttps://b.invalid\r\n",
        )
        self.assertEqual(self.get(path, file=4).body, b"Any\r\n5 KB\r\n")
        self.assertEqual(self.get(path, file=5).status, 404)
        self.db.execute(
            sa.update(GamespyPtFiles)
            .values({"description": sa.func.repeat(sa.literal("x"), sa.literal(254))})
            .execution_options(synchronize_session=False)
        )
        self.assertEqual(self.get(path, file=4).status, 500)

    def test_subscription(self):
        path = "/motd/validate.asp"
        uid = self.db.scalar(
            pg.insert(Users)
            .values({"email": "pt@example.invalid", "password": ""})
            .returning(Users.id)
            .execution_options(dml_strategy="orm")
        )
        self.db.execute(
            pg.insert(GamespyPtSubscriptions)
            .values({"user_id": sa.bindparam("p_uid"), "tier": 1})
            .execution_options(dml_strategy="orm"),
            {"p_uid": uid},
        )
        self.assertEqual(
            self.get(path, userid=uid, email="PT@example.invalid", cookie=61).body,
            b"\\isreg\\1\\cookie\\387\\",
        )
        self.assertEqual(
            self.get(path, userid=uid, email="other@example.invalid").body,
            b"\\isreg\\0",
        )
        self.db.execute(
            sa.update(GamespyPtSubscriptions)
            .values({"expires_at": sa.func.now()})
            .execution_options(synchronize_session=False)
        )
        self.assertEqual(
            self.get(path, userid=uid, email="pt@example.invalid").body, b"\\isreg\\0"
        )

    def test_head_and_bad_input(self):
        for path in ("/motd/vercheck.asp", "/motd/motd.asp"):
            self.assertEqual(
                run_pt(self.db, Request(method="HEAD", path=path)).status, 200
            )
            self.assertEqual(self.get(path).status, 400)
            self.assertEqual(
                self.get(path, productid=2**31, versionuniqueid="1").status, 400
            )
            self.assertEqual(
                self.get(path, productid=1, versionuniqueid="x" * 1025).status, 400
            )
        self.assertEqual(
            self.db.scalar(
                sa.select(sa.func.count()).select_from(GamespyPtUsageEvents)
            ),
            0,
        )
