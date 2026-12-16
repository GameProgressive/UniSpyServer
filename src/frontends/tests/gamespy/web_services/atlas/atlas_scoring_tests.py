import hashlib
import struct
import unittest
from uuid import UUID, uuid4

from core.contracts.web_services.altas.report import validate_snapshot


def sign(data: bytes):
    blank = data[:8] + bytes(16) + data[24:]
    return blank[:8] + hashlib.md5(blank).digest() + blank[24:]


def snapshot(
    a: UUID, b: UUID, *, flags=1, status=0, version=7, results=(0, 1), ranked=False
):
    # Equivalent to the SDK ReportStats two-player report. Integer keys are
    # big endian, floats little endian and strings have a 7-bit byte length.
    roster = struct.pack(">16sI16sI", a.bytes, 12, b.bytes, 8)
    outcomes = struct.pack(">4I", *results, *results)
    keys = (
        struct.pack(">HHiHHhHHbHH", 1, 0, -123456, 2, 1, -1234, 3, 2, -12, 4, 3)
        + b"\x82\x01"
        + b"x" * 130
        + struct.pack(">HH", 5, 4)
        + struct.pack("<f", 1.5)
        + struct.pack(">HHq", 6, 5, -1234567890123)
    )
    if ranked:
        keys += struct.pack(">HHb", 74, 2, 1)
    player = struct.pack(">HHHiH", 1, 9, 0, 42, 0)
    team = struct.pack(">HHHbH", 1, 11, 2, 1, 0)
    sections = (roster, bytes(32), outcomes, keys, player, team)
    header = struct.pack(
        ">II16sII6H6I",
        2,
        version,
        bytes(16),
        status,
        flags,
        2,
        2,
        6 + int(ranked),
        1,
        1,
        0,
        *map(len, sections),
    )
    return sign(header + b"".join(sections))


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
