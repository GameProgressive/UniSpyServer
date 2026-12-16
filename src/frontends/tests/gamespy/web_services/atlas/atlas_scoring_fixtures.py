import hashlib
import struct
from uuid import UUID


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
