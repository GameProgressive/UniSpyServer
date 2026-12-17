import hashlib
import struct
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from backends.protocols.gamespy.web_services import atlas_elo, atlas_scoring
from core.contracts.web_services.altas.report import HEADER, validate_snapshot
from core.settings import runtime_options


def report_for(*places: bytes):
    ids = [uuid4() for _ in places]
    n = len(ids)
    roster = b"".join(cid.bytes + bytes(4) for cid in ids)
    keys = b"".join(struct.pack(">HHHB", 1, 23, 3, len(p)) + p for p in places)
    sections = (roster, bytes(16 * n), bytes(4 * n), b"", keys, b"")
    raw = HEADER.pack(
        2, 7, bytes(16), 0, 3, n, 0, 0, n, 0, 0, *map(len, sections)
    ) + b"".join(sections)
    return validate_snapshot(raw[:8] + hashlib.md5(raw).digest() + raw[24:], ids[0])


class EloTests(unittest.TestCase):
    def test_record(self):
        report = report_for(b"1", b"2t2", b"2t2", b"4")
        owners = dict(zip(report.players, range(1, 5)))
        rows = [
            Mock(scope="Player", owner_id=i, rating=1000, played=0)
            for i in owners.values()
        ]
        db = Mock()
        db.scalars.return_value = rows
        with patch.dict(runtime_options, UNISPY_ATLAS_FFA_PLACE_KEYS="15:7:23"):
            self.assertIsNone(atlas_elo.placement_key(15, 8))
            self.assertIsNone(atlas_elo.placement_key(16, 7))
            atlas_scoring._record(db, 15, report, owners, "Overall", True)
        self.assertEqual([row.rating for row in rows], [1016, 1000, 1000, 984])

    def test_invalid_places(self):
        for places in [
            (b"1", b"2"),
            (b"1", b"1", b"3"),
            (b"1t2", b"1t2", b"2"),
            (b"1", b"2t1", b"3"),
            (b"1", b"-2", b"3"),
            (b"1", b"2t2", b"2t3"),
        ]:
            report = report_for(*places)
            with self.subTest(places=places), self.assertRaises(ValueError):
                atlas_elo.placements(report, 23, dict.fromkeys(report.players, 1000))

    def test_unequal_ratings(self):
        report = report_for(b"3", b"1", b"2")
        ratings = dict(zip(report.players, [1400, 1000, 1000]))
        self.assertEqual(
            list(atlas_elo.placements(report, 23, ratings).values()), [1371, 1023, 1007]
        )
        with self.assertRaises(ValueError):
            atlas_elo.placements(report, 24, ratings)

    def test_overflow(self):
        report = report_for(b"1", b"2", b"3")
        with self.assertRaises(ValueError):
            atlas_elo.placements(report, 23, dict.fromkeys(report.players, 2**31 - 1))
