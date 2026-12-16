"""PT SDK compatibility and usage classification."""

from core.settings import runtime_options
import unittest
from urllib.parse import urlencode

from sqlalchemy import text
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.protocols.gamespy import pt
from backends.protocols.gamespy.pt.handlers import PTHandler
from backends.protocols.gamespy.pt.requests import PTRequest
from core.contracts.gateway import Request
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
            text("""
            INSERT INTO gamespy.pt_current_versions (product_id,distribution_id,any_distribution,version_unique_id)
            VALUES (1,0,true,'2'), (1,3,false,'3')
        """)
        )
        self.db.execute(
            text("""
            INSERT INTO gamespy.pt_patch_routes
            (product_id,distribution_id,any_distribution,start_version,any_start_version,end_version,mandatory,file_id,download_url)
            VALUES (1,0,true,'',true,'2',false,4,NULL),
            (1,3,false,'',true,'3',false,5,NULL),(1,0,true,'1',false,'3',true,6,'https://example.invalid/p')
        """)
        )
        self.db.execute(
            text(
                "INSERT INTO gamespy.pt_versions(product_id,version_unique_id,display_name) VALUES (1,'3','Third')"
            )
        )
        self.assertEqual(
            self.get(productid=1, versionuniqueid="1", distid=3).body,
            b"\\newver\\1\\lockout\\1\\fpfileid\\6\\newvername\\Third\\dlurl\\https://example.invalid/p\\final\\",
        )
        self.assertIn(b"\\fpfileid\\4", self.get(productid=1, versionuniqueid="1").body)
        self.assertEqual(
            self.db.scalar(text("SELECT count(*) FROM gamespy.pt_usage_events")), 0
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
                text("SELECT event_kind FROM gamespy.pt_usage_events ORDER BY event_id")
            ).all(),
            ["install", "use", "upgrade", "use"],
        )
        totals = self.db.execute(
            text(
                "SELECT sum(installs),sum(upgrades),sum(uses) FROM gamespy.pt_usage_hourly"
            )
        ).one()
        self.assertEqual(tuple(totals), (1, 1, 4))
        self.assertEqual(
            self.db.scalar(
                text("SELECT gamename FROM gamespy.pt_products WHERE product_id=1")
            ),
            "title",
        )
        self.db.execute(
            text(
                "UPDATE gamespy.pt_versions SET internal=true WHERE version_unique_id='1'"
            )
        )
        self.assertEqual(
            self.get(productid=1, versionuniqueid="1").body, b"\\newver\\0\\final\\"
        )

    def test_file_lookup(self):
        path = "/dlfileraw.asp"
        self.db.execute(
            text(
                "INSERT INTO gamespy.pt_files VALUES (4,'','Any','5 KB'),(4,'sample','Sample','6 KB')"
            )
        )
        self.db.execute(
            text("""
            INSERT INTO gamespy.pt_file_mirrors VALUES (4,'sample',2,'B','https://b.invalid'),(4,'sample',1,'A','https://a.invalid')
        """)
        )
        self.assertEqual(
            self.get(path, file=4, gamename=" SAMPLE ").body,
            b"Sample\r\n6 KB\r\nA\thttps://a.invalid\r\nB\thttps://b.invalid\r\n",
        )
        self.assertEqual(self.get(path, file=4).body, b"Any\r\n5 KB\r\n")
        self.assertEqual(self.get(path, file=5).status, 404)
        self.db.execute(text("UPDATE gamespy.pt_files SET description=repeat('x',254)"))
        self.assertEqual(self.get(path, file=4).status, 500)

    def test_subscription(self):
        path = "/motd/validate.asp"
        uid = self.db.scalar(
            text(
                "INSERT INTO gamespy.users(email,password) VALUES ('pt@example.invalid','') RETURNING id"
            )
        )
        self.db.execute(
            text("INSERT INTO gamespy.pt_subscriptions(user_id,tier) VALUES (:uid,1)"),
            {"uid": uid},
        )
        self.assertEqual(
            self.get(path, userid=uid, email="PT@example.invalid", cookie=61).body,
            b"\\isreg\\1\\cookie\\387\\",
        )
        self.assertEqual(
            self.get(path, userid=uid, email="other@example.invalid").body,
            b"\\isreg\\0",
        )
        self.db.execute(text("UPDATE gamespy.pt_subscriptions SET expires_at=now()"))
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
            self.db.scalar(text("SELECT count(*) FROM gamespy.pt_usage_events")), 0
        )
