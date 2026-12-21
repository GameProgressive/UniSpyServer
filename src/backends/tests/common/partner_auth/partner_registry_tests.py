"""Partner trust boundaries, transactional identity mapping and signed lookups."""

import secrets
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.gamespy import Profiles, SubProfiles, Users
from backends.library.database.partner_auth import (
    Partner,
    PartnerAccount,
    PartnerKey,
    PartnerProfile,
    PartnerRule,
    PartnerToken,
)
from backends.protocols.gamespy.partner import provision
from backends.routers.common import partner_auth
from backends.routers.home import app
from backends.services.partner_auth import service, wire
from core.contracts.partner_auth import ResolveRequest
from core.settings import runtime_options

URL = "/internal/partner-auth/resolve"


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1",
    "disposable PostgreSQL",
)
class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))
        self.issuer = "nas-" + uuid4().hex
        self.partner = Partner(issuer=self.issuer)
        self.db.add(self.partner)
        self.db.flush()
        self.rule = PartnerRule(issuer=self.issuer, partner_id=11, namespace_id=16)
        self.db.add(self.rule)
        self.token, self.challenge = self.grant()

    def grant(self, account="stable-account", persona="first"):
        return service.issue(
            binding="test-grant",
            self.db,
            issuer=self.issuer,
            partner_id=11,
            namespace_id=16,
            account_key=account,
            profile_key=persona,
            nick="CommonNick",
            uniquenick="CommonNick",
        )

    def record(self, token):
        record = service.resolve(self.db, token, 0, 0)
        assert record is not None
        return record

    def test_grants_disabled_expired_and_revoked_do_not_fall_through(self):
        digest = wire.opaque_token_hash(self.token)
        row = self.db.get(PartnerToken, digest)
        assert row
        self.assertNotIn(self.token, str(row.attributes))
        self.assertEqual(self.record(self.token).partner_challenge, self.challenge)
        self.partner.resolver_url = "https://example.invalid"
        with patch.object(wire, "resolve") as outbound:
            self.rule.enabled = False
            self.assertIsNone(service.resolve(self.db, self.token, 11, 16))
            self.rule.enabled = True
            self.partner.enabled = False
            self.assertIsNone(service.resolve(self.db, self.token, 11, 16))
            self.partner.enabled = True
            row.expires_at = int(time.time()) - 1
            self.assertIsNone(service.resolve(self.db, self.token, 11, 16))
            row.expires_at = int(time.time()) + 60
            self.assertTrue(service.revoke(self.db, self.token))
            self.assertIsNone(service.resolve(self.db, self.token, 11, 16))
            outbound.assert_not_called()

    def test_account_persona_namespace_and_nickname_collisions(self):
        def bind(token):
            result = provision(self.db, self.record(token), "gmtest", 1)
            assert result is not None
            return result

        first, profile, sub = bind(self.token)
        second, another, other = bind(self.grant(persona="next")[0])
        self.assertIs(first, second)
        self.assertNotEqual(profile.id, another.id)
        self.assertNotEqual(profile.nick, another.nick)
        self.assertNotEqual(sub.unique_nick, other.unique_nick)
        other_token = self.grant(account="other")[0]
        self.assertIsNone(provision(self.db, self.record(other_token), "gmtest", 1))
        self.assertEqual(bind(self.grant()[0])[1].id, profile.id)
        self.rule.game_names = ["OtherGame"]
        self.assertIsNone(provision(self.db, self.record(self.token), "gmtest", 1))
        self.assertEqual(
            self.db.query(PartnerAccount).filter_by(issuer=self.issuer).count(), 1
        )

    def test_no_multicast_and_no_unapproved_context(self):
        self.partner.resolver_url = "https://example.invalid"
        signed = self.record(self.token)
        reply = signed.model_copy(update={"namespaceid": 88})
        with patch.object(wire, "resolve", return_value=reply) as outbound:
            self.assertIsNone(service.resolve(self.db, "other", 11, 16))
            outbound.assert_called_once()
            self.db.add(Partner(issuer="other"))
            self.db.flush()
            self.db.add(PartnerRule(issuer="other", partner_id=11, namespace_id=16))
            self.assertIsNone(service.resolve(self.db, "unknown", 11, 16))
            self.assertIsNone(service.resolve(self.db, "unknown", None, None))
            outbound.assert_called_once()

    def test_signed_resolver_authority_and_replay(self):
        private = secrets.token_hex(32)
        signing = wire.SigningKey("client", secrets.token_hex(32))
        responder = wire.SigningKey("response", private)
        public = wire.PublicKey("response", responder.public_key_base64())
        self.db.add(
            PartnerKey(
                issuer=self.issuer,
                purpose="request",
                key_id="client",
                public_key=signing.public_key_base64(),
            )
        )
        self.db.flush()
        self.enterContext(
            patch.object(partner_auth, "get_engine", return_value=self.db.connection())
        )
        # A rejected request must roll back its savepoint, not the test fixture.
        self.enterContext(
            patch.object(
                partner_auth,
                "Session",
                partial(Session, join_transaction_mode="create_savepoint"),
            )
        )
        env = {
            "UNISPY_PARTNER_AUTH_RESOLVER_ISSUER": self.issuer,
            "UNISPY_PARTNER_AUTH_RESOLVER_RESPONSE_KEY_ID": "response",
            "UNISPY_PARTNER_AUTH_RESOLVER_RESPONSE_PRIVATE_KEY": private,
        }
        client = TestClient(app)
        self.addCleanup(client.close)
        query = ResolveRequest(authtoken=self.token, partnerid=0, namespaceid=0)
        body, headers = wire.sign_request(query, signing)
        with patch.dict(runtime_options, env):
            bad = client.post(URL, content=body + b" ", headers=headers)
            self.assertEqual(bad.status_code, 401)
            self.assertNotIn(self.token, bad.text)
            self.assertEqual(client.post(URL, content=b"0" * 16385).status_code, 413)
            response = client.post(URL, content=body, headers=headers)
            self.assertEqual(response.status_code, 200)
            record = wire.verify_response(
                response.headers, response.content, [public], query
            )
            assert record is not None
            self.assertEqual((record.partnerid, record.namespaceid), (11, 16))
            self.assertEqual(record.partner_challenge, self.challenge)
            self.assertNotIn(self.token, response.text)
            self.assertEqual(
                client.post(URL, content=body, headers=headers).status_code, 401
            )
            service.revoke(self.db, self.token)
            self.db.flush()
            body, headers = wire.sign_request(
                ResolveRequest(authtoken=self.token), signing
            )
            self.assertEqual(
                client.post(URL, content=body, headers=headers).status_code, 404
            )

            self.assertEqual(
                client.post(URL, content=body, headers=headers).status_code, 401
            )

    def test_concurrent_first_use(self):
        self.db.commit()
        self.addCleanup(self.clean_concurrent)

        def connect(_):
            with Session(get_engine()) as db, db.begin():
                record = service.resolve(db, self.token, 11, 16)
                assert record
                identity = provision(db, record, "gmtest", 1)
                assert identity
                return tuple(obj.id for obj in identity)

        with ThreadPoolExecutor(max_workers=5) as workers:
            ids = set(workers.map(connect, range(5)))
        self.assertEqual(len(ids), 1)

    def clean_concurrent(self):
        with Session(get_engine()) as db, db.begin():
            users = list(
                db.scalars(select(PartnerAccount.user_id).filter_by(issuer=self.issuer))
            )
            profiles = list(
                db.scalars(
                    select(PartnerProfile.profile_id).filter_by(issuer=self.issuer)
                )
            )
            for model in (
                PartnerProfile,
                PartnerAccount,
                PartnerToken,
                PartnerRule,
                Partner,
            ):
                db.execute(delete(model).where(model.issuer == self.issuer))
            db.execute(delete(SubProfiles).where(SubProfiles.profile_id.in_(profiles)))
            db.execute(delete(Profiles).where(Profiles.id.in_(profiles)))
            db.execute(delete(Users).where(Users.id.in_(users)))
