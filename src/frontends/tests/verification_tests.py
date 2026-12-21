import unittest

from frontends.library.passwords import enroll, unlock
from frontends.verification import operations


class VerificationTests(unittest.TestCase):
    def test_provisioning_matches_login(self):
        grant, envelope = enroll("fesl", b"test-only")
        self.assertEqual(unlock("fesl", b"test-only", envelope), grant)
        self.assertEqual(unlock("fesl", b"wrong", envelope), "")
        self.assertEqual(unlock("mas", b"test-only", envelope), "")

    def test_reject_changed_friend_request(self):
        row = (11, 12, 7, "2026-01-01")
        signature = operations.buddy_signatures([row])[0]
        self.assertTrue(operations.buddy_verify(row, signature))
        self.assertFalse(operations.buddy_verify((11, 13, 7, row[3]), signature))

    def test_invalid_stats_and_product_key(self):
        self.assertFalse(operations.statistics(1, "1", None, [(None, "")]))
        self.assertFalse(operations.statistics(0, "1", "0", [("secret", "")]))
        for reauth in (False, True):
            self.assertFalse(
                operations.cdkey("key", "0" * 32, "challenge", "0" * 72, reauth)
            )

    def test_legacy_report_conversion(self):
        from hashlib import sha256
        from uuid import uuid4

        from core.contracts.web_services.altas.report import report_model
        from frontends.tests.gamespy.web_services.atlas.atlas_scoring_fixtures import (
            snapshot,
        )
        from frontends.verification.prepare import convert

        a, b = uuid4(), uuid4()
        raw = snapshot(a, b)
        import json

        converted = json.loads(convert("atlas", raw, a))
        self.assertEqual(converted["report_digest"], sha256(raw).hexdigest())
        self.assertEqual(
            set(report_model.validate_python(converted["snapshot"]).players), {a, b}
        )
        with self.assertRaises(ValueError):
            convert("atlas", raw[:-1], a)

    def test_offline_account_imports(self):
        import json

        from frontends.verification.prepare import convert

        record = json.loads(
            convert("fesl", b'[{"login":"user","password":"test-only"}]')
        )[0]
        self.assertNotIn("password", record)
        self.assertEqual(
            unlock("fesl", b"test-only", record["grant_envelope"]),
            record["account_grant"],
        )
        mas = convert("medius", b"user:test-only").decode().strip()
        name, grant, envelope = mas.split(":")
        self.assertEqual(name, "user")
        self.assertEqual(unlock("mas", b"test-only", envelope), grant)

    def test_local_proof_is_bound_to_challenge(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from core.contracts.presence_connection_manager.enums import LoginType
        from frontends.verification.login import generate_proof, prepare_login

        mode = LoginType.UNIQUENICK_NAMESPACE_ID
        req = SimpleNamespace(
            type=mode,
            user_data="player",
            partner_id=0,
            user_challenge="client",
            server_challenge="server",
            response=generate_proof("player", mode, 0, "client", "server", "candidate"),
        )
        with patch("frontends.verification.local.credential", return_value="candidate"):
            self.assertEqual(
                prepare_login(req),
                generate_proof("player", mode, 0, "server", "client", "candidate"),
            )
            req.user_challenge = "other"
            self.assertFalse(prepare_login(req))
            self.assertFalse(req.local_candidate)
