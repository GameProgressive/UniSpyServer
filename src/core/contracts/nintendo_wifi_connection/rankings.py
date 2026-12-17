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

    def response_proof(self, message: bytes) -> str:
        payload = self.salt + base64.urlsafe_b64encode(message) + self.salt
        return hashlib.sha1(payload).hexdigest()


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


class Codec(NamedTuple):
    multiplier: int
    increment: int
    modulus: int
    secret: int


from pydantic import Field

from . import http as http


class GameStats2Result(http.NintendoHttpResultBase):
    proof: str | None = Field(default=None, pattern=r"^[0-9a-f]{40}$", repr=False)
