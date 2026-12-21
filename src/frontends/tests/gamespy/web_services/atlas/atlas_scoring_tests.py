import struct
import unittest
from uuid import uuid4

from frontends.gamespy.protocols.web_services.modules.atlas.report import (
    validate_snapshot,
)

from .atlas_scoring_fixtures import sign, snapshot


class ReportTests(unittest.TestCase):
    def test_sdk_types_and_roster_order(self):
        a, b = uuid4(), uuid4()
        report = validate_snapshot(snapshot(a, b), a)
        self.assertEqual(
            report.values,
            {1: -123456, 2: -1234, 3: -12, 4: b"x" * 130, 5: 1.5, 6: -1234567890123},
        )
        self.assertEqual(report.players[a].values, {9: 42})
        self.assertEqual(report.players[b].result, 1)
        self.assertEqual(report.teams, {12: (0, {11: 1}), 8: (1, {})})

    def test_bad_sections_outcomes_and_checksums(self):
        a, b = uuid4(), uuid4()
        valid = snapshot(a, b)
        for data in (
            valid[:48],
            sign(valid[:-1]),
            valid[:-1] + b"Z",
            snapshot(a, a),
            snapshot(a, b, flags=4),
            snapshot(a, b, status=3),
            snapshot(a, b, results=(0, 6)),
            sign(valid[:36] + b"\x00\x01" + valid[38:]),
            sign(
                valid.replace(struct.pack("<f", 1.5), struct.pack("<f", float("nan")))
            ),
        ):
            with self.assertRaises(ValueError):
                validate_snapshot(data, a)
        with self.assertRaises(ValueError):
            validate_snapshot(valid, uuid4())
