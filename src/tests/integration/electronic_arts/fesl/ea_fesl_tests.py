from frontends.library.passwords import enroll, unlock
import secrets
import unittest
from unittest.mock import patch

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.partner_auth import Partner, PartnerRule
from backends.library.database.protocols.electronic_arts import (
    EaFeslAccounts,
    EaFeslGrants,
    EaFeslSessions,
    EaFeslTitleData,
)
from backends.protocols.electronic_arts.fesl.provision import Account, seed
from backends.routers.electronic_arts.fesl import COMMANDS as FESL_COMMANDS
from backends.services.partner_auth.service import resolve
from frontends.electronic_arts.library.codec import decode, encode
from core.contracts.gateway import Request
from core.settings import runtime_options
from tests.integration.support.protocol_helpers import commands_in_session

handle = commands_in_session("FESL", FESL_COMMANDS)


class FrameTests(unittest.TestCase):
    def test_bad_verifier(self):
        self.assertFalse(unlock("fesl", b"x", "x"))
        self.assertFalse(unlock("fesl", b"x", "$fesl$pbkdf2-sha256$v1$600000$bad$bad"))


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "disposable PostgreSQL"
)
class SessionTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))
        self.enterContext(
            patch.dict(
                runtime_options,
                {
                    "UNISPY_FESL_DOMAIN": "example",
                    "UNISPY_FESL_THEATER_SERVER_PORT": "18056",
                    "UNISPY_FESL_REMOTE_AUTH_ISSUER": "ea_test",
                    "UNISPY_FESL_GAMESPY_PARTNERID": "10",
                    "UNISPY_FESL_GAMESPY_NAMESPACEID": "20",
                    "UNISPY_FESL_REMOTE_AUTH_TOKEN_TTL_SECS": "60",
                },
            )
        )
        runtime_options.pop("UNISPY_FESL_LOGIN_CRYPTO_PRIVATE_KEY_FILE", None)
        self.request = Request(method="TCP", path="/server", connection_id="origin")
        self.password = secrets.token_hex(16)
        self.grant, self.envelope = enroll("fesl", self.password.encode())

    def seed(self):
        seed(
            self.db,
            [
                Account.model_validate(
                    {
                        "user_id": 42,
                        "account_profile_id": 100,
                        "login": "example",
                        "email": "case@example.invalid",
                        "account_grant": self.grant,
                        "grant_envelope": self.envelope,
                        "display_name": "Case",
                        "country": "DE",
                        "country_description": "Germany",
                        "date_of_birth": {"year": 1995, "day": 5, "month": 6},
                        "personas": [
                            {"profile_id": 101, "name": "First"},
                            {"profile_id": 102, "name": "Second"},
                        ],
                        "game_features": [
                            {
                                "game_feature_id": "feature",
                                "status": 1,
                                "entitlement_expiration_days": 4,
                            }
                        ],
                        "entitlements": [
                            {
                                "entitlement_id": "1",
                                "entitlement_tag": "DELUXE",
                                "status": "ACTIVE",
                                "group_name": "game",
                                "product_catalog": "main",
                                "product_id": "1001",
                                "attributes": [{"name": "limit", "value": "3"}],
                            }
                        ],
                    }
                )
            ],
        )

    def send(self, txn: str, kind: str = "acct", **data):
        self.request.body = encode(kind, 123, {"TXN": txn, "TID": 7, **data})
        return handle(self.db, self.request)

    def answer(self, txn: str, kind: str = "acct", **data):
        return decode(self.send(txn, kind, **data).body)

    def test_handshake_and_title(self):
        self.db.execute(
            pg.insert(EaFeslTitleData)
            .values(
                {
                    "domain": "example",
                    "min_ping_sites_to_ping": 1,
                    "ping_sites": [{"name": "test", "addr": "localhost", "type": 1}],
                    "telemetry_token": "test",
                }
            )
            .execution_options(dml_strategy="orm")
        )
        response = handle(self.db, self.request.model_copy(update={"method": "OPEN"}))
        self.assertFalse(response.close)
        hello = self.answer("Hello", "fsys")
        self.assertEqual(hello.identifier, 0x80000001)
        self.assertEqual(hello.get("theaterPort"), "18056")
        self.assertEqual(hello.tid, "7")
        self.assertFalse(self.send("Ping", "fsys").body)
        self.assertFalse(self.send("Unknown").body)
        tick = handle(self.db, self.request.model_copy(update={"method": "TICK"}))
        self.assertEqual(decode(tick.body).get("TXN"), "MemCheck")
        ping = self.answer("GetPingSites", "fsys")
        self.assertEqual(ping.identifier, 0x80000002)
        self.assertEqual(ping.get("pingSites.0.addr"), "localhost")
        self.assertEqual(self.answer("GetTelemetryToken").get("telemetryToken"), "test")
        goodbye = self.send("Goodbye", "fsys")
        self.assertTrue(goodbye.close)
        self.assertEqual(decode(goodbye.body).identifier, 123)
        self.assertEqual(
            self.db.scalar(sa.select(sa.func.count()).select_from(EaFeslSessions)), 0
        )

    def test_private_account(self):
        self.seed()
        self.assertEqual(self.answer("GetAccount").get("errorCode"), "122")
        self.assertEqual(
            self.answer("Login", name="example", password="bad").get("errorCode"), "122"
        )
        self.assertEqual(
            self.answer(
                "Login", name="example", password=self.password, encryptedInfo="%XX"
            ).get("errorCode"),
            "122",
        )
        login = self.answer(
            "NuLogin",
            nuid="CASE@example.invalid",
            password=self.password,
            returnEncryptedInfo=1,
        )
        self.assertEqual(login.get("profileId"), "100")
        self.assertEqual(len(login.get("lkey")), 24)
        self.assertEqual(
            login.get("entitledGameFeatureWrappers.0.gameFeatureId"), "feature"
        )
        self.assertEqual(self.answer("GetAccount").get("dobYear"), "1995")
        self.assertEqual(self.answer("GetSubAccounts").get("subAccounts.0"), '"First"')
        self.assertEqual(self.answer("NuGetPersonas").get("personas.1"), '"Second"')
        self.assertEqual(
            self.answer("NuLoginPersona", name="unknown").get("errorCode"), "122"
        )
        self.assertEqual(
            self.answer("LoginSubAccount", subAccount="second").get("lkey"),
            login.get("lkey"),
        )
        self.assertEqual(
            self.answer("NuGetEntitlementCount", productId="404").get("count"), "0"
        )
        self.assertEqual(
            self.answer("NuGetEntitlements", entitlementTag=" deluxe ").get(
                "entitlements.0.attributes.0.value"
            ),
            "3",
        )
        self.assertEqual(self.answer("NuEntitleUser").get("errorCode"), "181")
        self.request.connection_id = "next"
        self.assertEqual(self.answer("GetAccount").get("errorCode"), "122")
        self.assertEqual(
            self.answer("Login", encryptedInfo=login.get("encryptedLoginInfo")).get(
                "userId"
            ),
            "42",
        )
        self.db.execute(
            sa.update(EaFeslAccounts)
            .values({"enabled": sa.false()})
            .execution_options(synchronize_session=False)
        )
        self.assertEqual(self.answer("GetAccount").get("errorCode"), "122")
        self.db.execute(
            sa.update(EaFeslSessions)
            .values({"expires_at": sa.func.now()})
            .execution_options(synchronize_session=False)
        )
        self.assertTrue(self.send("GetAccount").close)

    def test_gamespy_handoff(self):
        self.seed()
        self.answer("Login", name="example", password=self.password)
        self.answer("NuLoginPersona", name="second")
        self.assertEqual(self.answer("GameSpyPreAuth").get("errorCode"), "122")
        self.db.execute(
            pg.insert(Partner)
            .values({"issuer": "ea_test"})
            .execution_options(dml_strategy="orm")
        )
        self.db.execute(
            pg.insert(PartnerRule)
            .values(
                {
                    "issuer": "ea_test",
                    "partner_id": 10,
                    "namespace_id": 20,
                }
            )
            .execution_options(dml_strategy="orm")
        )
        response = self.answer("GameSpyPreAuth")
        ticket = response.get("ticket")
        self.assertEqual(len(ticket), 32)
        self.assertEqual(len(response.get("challenge")), 16)
        # The issued context supersedes placeholder IDs supplied by an SDK.
        proof = resolve(self.db, ticket, 11, 20)
        assert proof
        self.assertEqual((proof.partnerid, proof.namespaceid), (10, 20))
        self.assertEqual(proof.partner_account_key, "42")
        self.assertEqual(proof.partner_profile_key, "102")
        self.assertEqual(proof.nick, "Second")
        from frontends.verification.login import partner_binding

        self.assertEqual(
            proof.partner_challenge, partner_binding(ticket, response.get("challenge"))
        )
        self.assertNotEqual(
            ticket,
            self.db.scalar(
                sa.select(EaFeslGrants.token_hash).select_from(EaFeslGrants)
            ),
        )
        for _ in range(15):
            self.assertTrue(self.answer("GameSpyPreAuth").get("ticket"))
        self.assertEqual(self.answer("GameSpyPreAuth").get("errorCode"), "122")
