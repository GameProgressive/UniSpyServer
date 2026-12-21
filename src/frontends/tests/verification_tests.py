import unittest
from base64 import b64decode

from frontends.library.passwords import derive
from frontends.verification import operations


class VerificationTests(unittest.TestCase):
    def test_provisioning_matches_login(self):
        verifier = operations.fesl("test-only")
        prefix, salt, digest = verifier.rsplit("$", 2)
        self.assertEqual(prefix, "$fesl$pbkdf2-sha256$v1$600000")
        salt_hex = b64decode(salt).hex()
        candidate = derive(b"test-only", salt_hex)
        self.assertEqual(candidate[16:], b64decode(digest))
        self.assertEqual(operations.medius("test-only", salt_hex), candidate.hex())
        with self.assertRaises(ValueError):
            operations.medius("test-only", "")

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
