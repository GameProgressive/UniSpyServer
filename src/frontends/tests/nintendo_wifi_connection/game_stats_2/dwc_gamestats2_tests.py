import base64
import unittest

from core.contracts.nintendo_wifi_connection.rankings import (
    Mode,
    Query,
    TitleKey,
    Upload,
)
from frontends.nintendo_wifi_connection.protocols.game_stats_2.contracts.rankings import (
    decode,
)

from .dwc_gamestats2_fixtures import _KEY, _packet, _query

# Synthetic title, with a nontrivial modulus to exercise every cipher byte.


class PacketTests(unittest.TestCase):
    def test_versions_and_limits(self):
        key = TitleKey.parse(_KEY)
        for v2 in (False, True):
            for score in (-2147483648, -1, 0, 2147483647):
                blob = b"p" * 764
                packet = _packet(5, score, blob, v2=v2, category=1000)
                self.assertEqual(
                    decode(key, "put2.asp" if v2 else "put.asp", 5, packet),
                    Upload(4, 1000, score, blob),
                )
            order = _query(5, 0, since=60, v2=v2)
            self.assertEqual(
                decode(key, "get2.asp" if v2 else "get.asp", 5, order),
                Query(4, 1, Mode.ORDER, True, 1, 60, []),
            )
        full = _query(5, 3, friends=range(1, 65), limit=65)
        decoded = decode(key, "get2.asp", 5, full)
        self.assertIsInstance(decoded, Query)
        assert isinstance(decoded, Query)
        self.assertEqual(len(decoded.friends), 63)
        self.assertNotIn(5, decoded.friends)

    def test_reject_corrupt_mismatched_and_oversized_packets(self):
        key = TitleKey.parse(_KEY)
        broken = bytearray(base64.urlsafe_b64decode(_query()))
        broken[-1] ^= 1
        for raw in (
            "???",
            "AQ==",
            base64.urlsafe_b64encode(broken).decode(),
            _query(10),
            _query(region=0),
            _query(category=1001),
            _query(v2=False),
            _query(sort=2),
            _query(limit=31),
            _query(mode=2, limit=1),
            _query(mode=3, limit=66),
            _query(mode=3, friends=range(65)),
            _query(mode=6),
            _packet(20, 0, bytes(4)),
            _packet(20, 1, bytes(9)),
        ):
            with self.subTest(raw=raw[:20]), self.assertRaises(ValueError):
                decode(key, "get2.asp", 20, raw)
        with self.assertRaises(ValueError):
            decode(key, "put2.asp", 20, _packet(20, 1, bytes(765)))
        for bad in ("x", "A" * 52 + "0", "A" * 20 + "G" * 32, "A" * 20 + "0" * 32):
            with self.assertRaises(ValueError):
                TitleKey.parse(bad)
