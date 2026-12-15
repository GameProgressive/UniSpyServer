"""DWC GameStats2 ranking packets. Both generations use little-endian fields."""

import base64
import hashlib
import re
import struct
from enum import IntEnum
from typing import NamedTuple

UINT32_MAX = 0xFFFFFFFF
MAX_CATEGORY = 1000
MAX_USER_DATA = 764
MAX_FRIENDS = 64


class TitleKey(NamedTuple):
    salt: bytes
    multiplier: int
    increment: int
    modulus: int
    secret: int

    @classmethod
    def parse(cls, value: str) -> "TitleKey":
        if not value.isascii() or not re.fullmatch(r".{20}[0-9A-Fa-f]{32}", value):
            raise ValueError("Invalid GameStats2 title key")
        x, y, z, secret = struct.unpack(">4I", bytes.fromhex(value[20:]))
        if not z:
            raise ValueError("Zero GameStats2 modulus")
        return cls(value[:20].encode(), x, y, z, secret)

    def challenge_hash(self, token: bytes) -> str:
        return hashlib.sha1(self.salt + token).hexdigest()

    def sign(self, message: bytes) -> bytes:
        payload = self.salt + base64.urlsafe_b64encode(message) + self.salt
        return message + hashlib.sha1(payload).hexdigest().encode()

    def decrypt(self, encoded: str) -> bytes:
        # At most 28 bytes of header and 764 bytes of opaque player data.
        if len(encoded) > 1056:
            raise ValueError("Oversized request")
        raw = base64.b64decode(encoded, altchars=b"-_", validate=True)
        if len(raw) < 24 or base64.urlsafe_b64encode(raw).decode() != encoded:
            raise ValueError("Invalid packet encoding")

        # The checksum is the sole big-endian field. Its low word, after
        # removing the title constant, initializes the stream generator.
        checksum = int.from_bytes(raw[:4], "big") ^ self.secret
        seed = (checksum & 0xFFFF) * 0x10001
        data = bytearray(raw[4:])
        for i in range(len(data)):
            seed = (seed * self.multiplier + self.increment) % self.modulus
            data[i] ^= (seed >> 16) & 255
        if sum(data) != checksum:
            raise ValueError("Invalid checksum")
        return bytes(data)


class Mode(IntEnum):
    ORDER = 0
    TOP = 1
    NEAR = 2
    FRIENDS = 3
    NEAR_HIGH = 4
    NEAR_LOW = 5


class Upload(NamedTuple):
    region: int
    category: int
    score: int
    data: bytes


class Query(NamedTuple):
    region: int
    category: int
    mode: Mode
    descending: bool
    limit: int
    since_minutes: int
    friends: list[int]


class Ranking(NamedTuple):
    order: int
    pid: int
    score: int
    region: int
    updated_at: int
    data: bytes


def decode(key: TitleKey, endpoint: str, pid: int, encoded: str) -> Query | Upload:
    data = key.decrypt(encoded)
    if int.from_bytes(data[:4], "little") != pid:
        raise ValueError("Wrong profile ID")
    if endpoint.endswith("2.asp"):
        if len(data) < 24 or int.from_bytes(data[4:8], "little") != len(data) - 8:
            raise ValueError("Invalid v2 packet length")
        data = data[8:]
    else:
        data = data[4:]

    region, category, value, size = struct.unpack_from("<IIiI", data)
    params = data[16:]
    if not region or category > MAX_CATEGORY or size > len(params):
        raise ValueError("Invalid region, category or length")
    if endpoint.startswith("put"):
        if size > MAX_USER_DATA:
            raise ValueError("Oversized player data")
        return Upload(region, category, value, params[:size])

    mode = Mode(value)
    if size != len(params) or size % 4:
        raise ValueError("Invalid ranking block")
    if mode == Mode.ORDER:
        if size != 8:
            raise ValueError("Invalid order block")
        sort, since = struct.unpack("<II", params)
        limit, friends = 1, []
    else:
        maximum = 12 + MAX_FRIENDS * 4 if mode == Mode.FRIENDS else 12
        if not 12 <= size <= maximum:
            raise ValueError("Invalid ranking mode size")
        sort, limit, since = struct.unpack_from("<III", params)
        low = 1 if mode == Mode.TOP else 2
        high = MAX_FRIENDS + 1 if mode == Mode.FRIENDS else 30
        if not low <= limit <= high:
            raise ValueError("Invalid ranking limit")
        friends = list(
            dict.fromkeys(
                friend
                for (friend,) in struct.iter_unpack("<I", params[12:])
                if friend and friend != pid
            )
        )
    if sort not in (0, 1):
        raise ValueError("Unknown sort order")
    return Query(region, category, mode, bool(sort), limit, since, friends)


def rankings(
    key: TitleKey, mode: Mode, rows: list[Ranking], total: int, now: int
) -> bytes:
    message = bytearray(struct.pack("<III", mode, len(rows), min(total, UINT32_MAX)))
    for row in rows:
        padded = row.data + bytes(-len(row.data) % 4)
        age = min(max(0, now - row.updated_at) // 60, UINT32_MAX)
        message.extend(
            struct.pack(
                "<IIiIII",
                min(row.order, UINT32_MAX),
                row.pid,
                row.score,
                row.region,
                age,
                len(padded),
            )
        )
        message.extend(padded)
    return key.sign(bytes(message))
