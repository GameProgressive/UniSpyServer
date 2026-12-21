"""Direct2Game SOAP tests with a synthetic signing authority and local grants."""

import hashlib
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from xml.etree import ElementTree as ET

import sqlalchemy as sa
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.gamespy import Profiles, Users
from backends.library.database.protocols.gamespy import (
    GamespyDirect2gameAccounts,
    GamespyDirect2gameDownloads,
    GamespyDirect2gameEntitlements,
    GamespyDirect2gameItems,
    GamespyDirect2gameOrders,
    GamespyDirect2gameStores,
)
from backends.protocols.gamespy.direct2game.handlers import Direct2GameHandler
from backends.protocols.gamespy.direct2game.requests import Direct2GameRequest
from core.contracts.gateway import Request
from core.settings import runtime_options
from frontends.gamespy.protocols.direct2game.contracts import wire
from frontends.gamespy.protocols.direct2game.contracts.presentation import money
from frontends.gamespy.protocols.direct2game.contracts.requests import parse_cents
from frontends.gamespy.protocols.web_services.modules.auth.certificate import (
    server_data,
)
from frontends.verification.certificate import signed_data
from tests.integration.support.protocol_helpers import in_session

handle = in_session(Direct2GameHandler, Direct2GameRequest)


CATALOG = "/catalogservice.svc"
PURCHASE = "/purchaseservice.svc"
ACCOUNT = "/accountservice.svc"
SCOPE = "<version>1</version><region>eu</region><accesstoken>store</accesstoken>"


def purchase_input(
    *, root: str = "", price: str = "0.00", account: int = 2147483647
) -> str:
    return f"""<order><accountid>{account}</accountid>
        <culturecode>en</culturecode><currencycode>EUR</currencycode>
        <subtotal>{price}</subtotal><tax>0</tax><total>{price}</total>
        <rootorderid>{root}</rootorderid><orderitems><orderitem>
        <itemid>7</itemid><externalid>demo</externalid><name>Map &amp; Art</name>
        <price>{price}</price><tax>0</tax><quantity>1</quantity>
        <subtotal>{price}</subtotal><total>{price}</total></orderitem></orderitems></order>"""


class WireTests(unittest.TestCase):
    def test_money(self):
        for amount in (-(2**63), -1, 0, 321, 2**63 - 1):
            self.assertEqual(parse_cents(money(amount)), amount)
        self.assertEqual(parse_cents("5.8999"), 589)
        for text_value in (
            "-92233720368547758.09",
            "92233720368547758.08",
            "inf",
            "1e3",
            "1.0.3",
        ):
            with self.assertRaises(ValueError):
                parse_cents(text_value)

    def test_routing_and_errors(self):
        with Session() as db:
            for path in (CATALOG, PURCHASE, ACCOUNT):
                self.assertEqual(
                    handle(db, Request(method="GET", path=path)).body,
                    b"GameSpy Direct2Game endpoint",
                )
            self.assertEqual(handle(db, Request(method="GET", path="/")).status, 404)
            for body in (
                b"bad",
                b"<GetUserCreditCards/>",
                b"<!DOCTYPE e><GetAllItems/>",
                b"<GetAllItems><x></GetAllItems>",
            ):
                self.assertEqual(
                    handle(db, Request(method="POST", path=CATALOG, body=body)).status,
                    400,
                )
            req = Request(
                method="POST",
                path=ACCOUNT,
                body=b"<GetUserCreditCards><request><gameid>1</gameid><returnvalidonly>wrong</returnvalidonly></request></GetUserCreditCards>",
            )
            self.assertIn(b"Malformed request", handle(db, req).body)
            self.assertIn(
                b"Invalid certificate",
                handle(
                    db,
                    req.model_copy(
                        update={"body": req.body.replace(b"wrong", b"true")}
                    ),
                ).body,
            )


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class StoreTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))
        self.key = rsa.generate_private_key(65537, 1024)
        path = Path(self.enterContext(TemporaryDirectory())) / "auth.pem"
        path.write_bytes(
            self.key.public_key().public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
        )
        self.enterContext(patch.dict(runtime_options, UNISPY_AUTH_PUBLIC_KEY=str(path)))
        self.auth, self.profile = self.identity("Buyer")
        self.db.execute(
            pg.insert(GamespyDirect2gameStores)
            .values(
                {
                    "game_id": 1,
                    "version": 1,
                    "region": "eu",
                    "access_token": "store",
                    "extensions": {"theme": "blue"},
                }
            )
            .execution_options(dml_strategy="orm")
        )
        self.db.execute(
            pg.insert(GamespyDirect2gameItems)
            .values(
                [
                    {
                        "game_id": 1,
                        "version": 1,
                        "region": "eu",
                        "access_token": "store",
                        "item_id": 7,
                        "external_id": "demo",
                        "name": "Map & Art",
                        "package_id": 10,
                        "culture_code": "en",
                        "currency_code": "EUR",
                        "categories": pg.array([sa.literal("Art")]),
                    },
                    {
                        "game_id": 1,
                        "version": 1,
                        "region": "eu",
                        "access_token": "store",
                        "item_id": 8,
                        "external_id": "child",
                        "name": "Bonus",
                        "package_id": 11,
                        "culture_code": "en",
                        "currency_code": "EUR",
                        "categories": pg.array([sa.literal("Bonus")]),
                    },
                ]
            )
            .execution_options(dml_strategy="orm")
        )
        self.db.execute(
            pg.insert(GamespyDirect2gameDownloads)
            .values(
                [
                    {
                        "game_id": 1,
                        "item_id": 7,
                        "download_url_id": 42,
                        "file_id": 77,
                        "name": "Map",
                        "version": 2,
                        "url": "https://files.test/map",
                        "headers": {"X-Map": "demo"},
                        "requirement": "MANDATORY",
                    },
                    {
                        "game_id": 1,
                        "item_id": 8,
                        "download_url_id": 43,
                        "file_id": 78,
                        "name": "Bonus",
                        "version": 1,
                        "url": "https://files.test/bonus",
                        "headers": {},
                        "requirement": "OPTIONAL",
                    },
                ]
            )
            .execution_options(dml_strategy="orm")
        )

    def identity(self, name: str) -> tuple[str, int]:
        user = Users(email=f"{name}@example.test", password="unused")
        self.db.add(user)
        self.db.flush()
        profile = Profiles(user_id=user.id, nick=name)
        self.db.add(profile)
        self.db.flush()
        peer = rsa.generate_private_key(65537, 1024).private_numbers()
        private = peer.d.to_bytes(128)
        certificate = {
            "length": "0",
            "version": "1",
            "partnercode": "0",
            "namespaceid": "0",
            "userid": str(user.id),
            "profileid": str(profile.id),
            "expiretime": str(int(time.time()) + 300),
            "profilenick": name,
            "uniquenick": name,
            "cdkeyhash": "",
            "peerkeymodulus": peer.public_numbers.n.to_bytes(128).hex(),
            "peerkeyexponent": "010001",
            "serverdata": server_data(private),
        }
        certificate["signature"] = self.key.sign(
            signed_data(certificate), padding.PKCS1v15(), hashes.MD5()
        ).hex()
        proof = hashlib.md5(private.lstrip(b"\0")).hexdigest()
        xml = ET.Element("certificate")
        for key, value in certificate.items():
            ET.SubElement(xml, key).text = value
        return (
            ET.tostring(xml, encoding="unicode") + f"<proof>{proof}</proof>",
            profile.id,
        )

    def call(
        self, action: str, values: str = "", *, status: int = 0, auth: str | None = None
    ) -> ET.Element:
        if auth is None:
            auth = "" if action in wire.PUBLIC else self.auth
        path = next(
            path for path, actions in wire.ENDPOINTS.items() if action in actions
        )
        game = "" if action == "GetPlacedOrder" else "<gameid>1</gameid>"
        body = (
            f'<s:Envelope xmlns:s="{wire.SOAP}"><s:Body><{action} xmlns="{wire.NAMESPACE}">'
            f"<request>{game}{values}{auth}</request></{action}></s:Body></s:Envelope>"
        )
        request = Request(
            method="POST",
            path=path,
            body=body.encode(),
            headers={"soapaction": f'"{wire.NAMESPACE}/{action}"'},
        )
        result = handle(self.db, request)
        self.assertEqual(result.status, 200)
        root = ET.fromstring(result.body)
        for node in root.iter():
            node.tag = node.tag.rsplit("}", 1)[-1]
        data = root.find(".//" + action + "Result")
        assert data is not None
        self.assertEqual(
            data.findtext("status/code"), str(status), data.findtext("status/message")
        )
        return data

    def test_public_catalog(self):
        self.assertEqual(
            self.call("GetStoreAvailability", SCOPE).findtext("storestatusid"), "10"
        )
        self.assertEqual(
            self.call("GetStoreAvailability", SCOPE.replace("eu", "jp")).findtext(
                "storestatusid"
            ),
            "100",
        )
        self.assertEqual(
            self.call("GetStoreExtensionData", SCOPE).findtext(".//value"), "blue"
        )
        self.assertEqual(
            self.call("GetAllItems", SCOPE).findtext("catalogitemlist/count"), "2"
        )
        self.assertEqual(
            self.call("GetAllItems", SCOPE.replace("store", "other")).findtext(
                "catalogitemlist/count"
            ),
            "0",
        )
        self.assertEqual(
            self.call(
                "GetItemsByCategory", SCOPE + "<category><name>aRT</name></category>"
            ).findtext(".//itemid"),
            "7",
        )
        self.assertEqual(
            self.call("GetItemDetails", SCOPE + "<itemid>7</itemid>").findtext(
                ".//name"
            ),
            "Map & Art",
        )

    def test_certificate_and_quote_policy(self):
        self.call(
            "GetUserCreditCards", auth=self.auth.replace("Buyer", "Other"), status=3
        )
        self.call(
            "GetUserCreditCards",
            auth=self.auth.replace("<proof>", "<proof>00"),
            status=3,
        )
        self.assertEqual(
            self.call("GetUserCreditCards").findtext(".//accountid"), "2147483647"
        )
        self.call(
            "GetOrderTotal",
            purchase_input().replace("<quantity>1", "<quantity>0"),
            status=1,
        )
        quote = self.call("GetOrderTotal", purchase_input(price="4.00"))
        self.assertEqual(quote.findtext(".//orderitemstatuscode"), "31")
        self.assertEqual(quote.findtext(".//price"), "0.00")
        self.assertEqual(
            self.call("GetOrderTotal", purchase_input(account=42)).findtext(
                ".//orderstatuscode"
            ),
            "42",
        )
        self.call("PlaceOrder", purchase_input(root="not-quoted"), status=1)
        self.db.execute(
            sa.update(GamespyDirect2gameOrders)
            .values(
                {
                    "quoted_at": (
                        sa.func.now() - sa.cast(sa.literal("1 hour"), pg.INTERVAL)
                    )
                }
            )
            .execution_options(synchronize_session=False)
        )
        self.call("PlaceOrder", purchase_input(), status=1)

    def test_free_purchase_is_idempotent_and_scoped(self):
        file = "<fileid>77</fileid>"
        self.assertEqual(
            self.call("GetDownloadInfo", file).findtext("downloadinfo/status/code"),
            "220",
        )
        order = self.call("GetOrderTotal", purchase_input())
        root = order.findtext(".//rootorderid") or ""
        self.assertTrue(root)
        request = purchase_input(root=root)
        self.call(
            "PlaceOrder", request.replace("<subtotal>0.00", "<subtotal>1.00"), status=1
        )
        placed = self.call("PlaceOrder", request)
        self.assertEqual(placed.findtext(".//orderstatuscode"), "1")
        self.assertEqual(placed.findtext(".//fileid"), "77")
        self.assertEqual(
            self.call("PlaceOrder", purchase_input()).findtext(".//rootorderid"), root
        )
        self.assertEqual(
            self.call("GetPurchaseHistory", SCOPE).findtext("orderpurchases/count"), "1"
        )
        self.assertEqual(
            self.call("GetPurchaseHistory").findtext("orderpurchases/count"), "0"
        )
        self.assertEqual(
            self.call("GetDownloadInfo", file).findtext(".//url"),
            "https://files.test/map",
        )
        lookup = f"<rootorderid>{root}</rootorderid>"
        self.assertEqual(
            self.call("GetPlacedOrder", lookup).findtext(".//rootorderid"), root
        )
        other, _ = self.identity("Guest")
        self.call("GetPlacedOrder", lookup, status=1, auth=other)
        self.assertEqual(
            self.call("GetDownloadInfo", file, auth=other).findtext(
                "downloadinfo/status/code"
            ),
            "220",
        )
        self.assertEqual(
            self.call("CheckForContentUpdates").findtext(".//changetype"), "10"
        )
        updates = """<downloadeditems>
            <download><itemid>7</itemid><downloadurlid>42</downloadurlid><version>1</version></download>
            <download><itemid>8</itemid><downloadurlid>43</downloadurlid><version>1</version></download>
        </downloadeditems>"""
        self.assertEqual(
            [
                x.text
                for x in self.call("CheckForContentUpdates", updates).findall(
                    ".//changetype"
                )
            ],
            ["20", "30"],
        )
        self.call(
            "CheckForContentUpdates",
            updates.replace("<version>1", "<version>NaN"),
            status=1,
        )

    def test_pending_grants_and_bundles(self):
        self.db.execute(
            sa.update(GamespyDirect2gameItems)
            .values({"price_cents": 299})
            .where(GamespyDirect2gameItems.item_id == sa.literal(7))
            .execution_options(synchronize_session=False)
        )
        price = purchase_input(price="2.99")
        self.call("GetOrderTotal", price)
        self.assertEqual(
            self.call("PlaceOrder", price).findtext(".//orderstatuscode"), "60"
        )
        self.db.execute(
            pg.insert(GamespyDirect2gameAccounts)
            .values(
                {
                    "profile_id": sa.bindparam("p_profile"),
                    "game_id": 1,
                    "account_id": 9,
                    "label": "Local store",
                    "status_code": 61,
                }
            )
            .execution_options(dml_strategy="orm"),
            {"p_profile": self.profile},
        )
        self.db.execute(
            pg.insert(GamespyDirect2gameEntitlements)
            .values(
                {
                    "profile_id": sa.bindparam("p_profile"),
                    "game_id": 1,
                    "item_id": 7,
                    "licenses": {"demo": "test-only"},
                    "activation_code": "test-activation",
                    "included_items": pg.array([sa.literal(8)]),
                }
            )
            .execution_options(dml_strategy="orm"),
            {"p_profile": self.profile},
        )
        order = purchase_input(price="2.99", account=9)
        self.assertEqual(
            self.call("GetOrderTotal", order).findtext(".//orderstatuscode"), "61"
        )
        pending = self.call("PlaceOrder", order)
        self.assertIsNone(pending.find(".//license"))
        lookup = f"<rootorderid>{pending.findtext('.//rootorderid')}</rootorderid>"
        self.call("GetItemActivationData", "<packageid>10</packageid>", status=1)
        self.db.execute(
            sa.update(GamespyDirect2gameAccounts)
            .values({"status_code": 1})
            .execution_options(synchronize_session=False)
        )
        completed = self.call("GetPlacedOrder", lookup)
        self.assertEqual(completed.findtext(".//licensekey"), "test-only")
        self.assertEqual([x.text for x in completed.findall(".//fileid")], ["77", "78"])
        self.assertEqual(
            self.call("GetItemActivationData", "<packageid>10</packageid>").findtext(
                "activationcode"
            ),
            "test-activation",
        )
        self.assertEqual(
            self.call(
                "CheckForContentUpdates", "<requiredonly>true</requiredonly>"
            ).findtext("downloaditemupdates/count"),
            "1",
        )

    def test_recheck_prices_and_grants_on_placement(self):
        data = self.call("GetOrderTotal", purchase_input())
        root = data.findtext(".//rootorderid") or ""
        self.db.execute(
            sa.update(GamespyDirect2gameItems)
            .values({"price_cents": 50})
            .where(GamespyDirect2gameItems.item_id == sa.literal(7))
            .execution_options(synchronize_session=False)
        )
        denied = self.call("PlaceOrder", purchase_input(root=root))
        self.assertEqual(denied.findtext(".//orderstatuscode"), "60")
        self.assertIsNone(denied.find(".//fileid"))
        self.assertEqual(
            self.call("GetDownloadInfo", "<fileid>77</fileid>").findtext(
                "downloadinfo/status/code"
            ),
            "220",
        )
        self.db.execute(
            sa.update(GamespyDirect2gameItems)
            .values({"price_cents": 0})
            .where(GamespyDirect2gameItems.item_id == sa.literal(7))
            .execution_options(synchronize_session=False)
        )
        self.db.execute(
            pg.insert(GamespyDirect2gameEntitlements)
            .values(
                [
                    {
                        "profile_id": sa.bindparam("p_actor"),
                        "game_id": 1,
                        "item_id": 7,
                        "included_items": pg.array([sa.literal(8)]),
                        "licenses": {"demo": "test-only"},
                    },
                    {
                        "profile_id": sa.bindparam("p_actor"),
                        "game_id": 1,
                        "item_id": 8,
                        "included_items": pg.array([sa.literal(7)]),
                        "licenses": {},
                    },
                ]
            )
            .execution_options(dml_strategy="orm"),
            {"p_actor": self.profile},
        )
        data = self.call("GetOrderTotal", purchase_input())
        second = data.findtext(".//rootorderid") or ""
        denied = self.call("PlaceOrder", purchase_input(root=second))
        self.assertEqual(denied.findtext(".//orderstatuscode"), "60")
        self.assertIsNone(denied.find(".//licensekey"))
        self.assertEqual(
            self.call("CheckForContentUpdates").findtext("downloaditemupdates/count"),
            "0",
        )
