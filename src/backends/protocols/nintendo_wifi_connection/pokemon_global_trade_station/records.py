"""Little-endian deposit records used by the Gen IV and V World Exchange."""

import struct
from datetime import UTC, datetime
from typing import NamedTuple

# Offset 0xEC follows the opaque, game-specific part of the record.
_FIELDS = struct.Struct("<HBBHBBB")


class Criteria(NamedTuple):
    species: int
    gender: int
    level: int
    wanted_species: int
    wanted_gender: int
    min_level: int
    max_level: int

    @classmethod
    def from_record(cls, record: bytes) -> "Criteria":
        return cls(*_FIELDS.unpack_from(record, 0xEC))

    def valid(self) -> bool:
        return (
            self.species != 0
            and self.wanted_species != 0
            and 1 <= self.level <= 100
            and self.gender <= 3
            and self.wanted_gender <= 3
            and (self.max_level == 0 or self.min_level <= self.max_level)
        )

    def accepts(self, partner: "Criteria") -> bool:
        return (
            self.wanted_species == partner.species
            and self.wanted_gender in (3, partner.gender)
            and self.min_level <= partner.level <= (self.max_level or 255)
        )


def _stamp(timestamp: int) -> bytes:
    now = datetime.fromtimestamp(timestamp, UTC)
    return struct.pack(
        "<xBBBBBH", now.second, now.minute, now.hour, now.day, now.month, now.year
    )


def exchange_flag(generation: int) -> int:
    return 0x121 if generation == 4 else 0x123


def deposit(generation: int, record: bytes, pid: int, now: int) -> bytes:
    body = bytearray(record)
    body[0xF8:0x100] = _stamp(now)
    body[0x100:0x108] = bytes(8)
    struct.pack_into("<I", body, 0x108, pid)
    body[exchange_flag(generation)] = 0
    return bytes(body)


def trade(generation: int, upload: bytes, target: bytes, now: int) -> bytes:
    """Return the uploaded data with the original listing's search fields, owner and time."""
    body = bytearray(upload)
    body[0xEC:0xF5] = target[0xEC:0xF5]
    body[0xF8:0x100] = target[0xF8:0x100]
    body[0x100:0x108] = _stamp(now)
    body[0x108:0x10C] = target[0x108:0x10C]
    body[exchange_flag(generation)] = 1
    return bytes(body)
