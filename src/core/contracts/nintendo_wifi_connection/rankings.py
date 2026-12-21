from enum import IntEnum
from typing import NamedTuple

UINT32_MAX = 0xFFFFFFFF
MAX_CATEGORY = 1000
MAX_USER_DATA = 764
MAX_FRIENDS = 64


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


from . import http


class GameStats2Result(http.NintendoHttpResultBase):
    page: tuple[Mode, list[Ranking], int, int] | None = None
    outcome: str = ""
    export_rows: list[tuple[int, Ranking]] | None = None
