"""Validate the six sections of an SDK v2 SC snapshot before storing it."""

import hashlib
import math
import struct
from typing import NamedTuple
from uuid import UUID

HEADER = struct.Struct(">II16sII6H6I")
MAX_REPORT = 1024 * 1024
# Integer values are in network byte order, but sciSerializeFloat writes LE.
FORMATS = {0: ">i", 1: ">h", 2: ">b", 4: "<f", 5: ">q"}
type Values = dict[int, int | float | bytes]


class Player(NamedTuple):
    team: int
    result: int
    values: Values


class Report(NamedTuple):
    version: int
    status: int
    authoritative: bool
    relative: bool
    values: Values
    players: dict[UUID, Player]
    teams: dict[int, tuple[int, Values]]


class Section:
    def __init__(self, data: bytes):
        self.data = data
        self.offset = 0

    def read(self, fmt: str):
        size = struct.calcsize(fmt)
        if self.offset + size > len(self.data):
            raise ValueError("Truncated report key")
        value = struct.unpack_from(fmt, self.data, self.offset)[0]
        self.offset += size
        return value

    def string(self) -> bytes:
        size = 0
        for shift in range(0, 35, 7):
            byte = self.read("B")
            size |= (byte & 127) << shift
            if not byte & 128:
                end = self.offset + size
                if end > len(self.data):
                    raise ValueError("Truncated report string")
                value = self.data[self.offset : end]
                self.offset = end
                return value
        raise ValueError("Invalid report string length")

    def values(self, count: int) -> Values:
        values: Values = {}
        for _ in range(count):
            key, kind = self.read(">H"), self.read(">H")
            if key in values:
                raise ValueError("Duplicate report key")
            if kind == 3:
                values[key] = self.string()
            elif kind in FORMATS:
                value = self.read(FORMATS[kind])
                if kind == 4 and not math.isfinite(value):
                    raise ValueError("Non-finite report float")
                values[key] = value
            else:
                raise ValueError("Unknown report key type")
        return values

    def entities(self, maximum: int, total: int) -> list[Values]:
        entities: list[Values] = []
        while self.offset < len(self.data):
            if len(entities) == maximum:
                raise ValueError("Unexpected report entity")
            values = self.values(self.read(">H"))
            total -= len(values)
            entities.append(values)
        if total:
            raise ValueError("Incorrect entity key count")
        entities.extend({} for _ in range(maximum - len(entities)))
        return entities


def validate_snapshot(payload: bytes, connection: UUID) -> Report:
    if not HEADER.size <= len(payload) <= MAX_REPORT:
        raise ValueError("Invalid report size")
    (
        protocol,
        version,
        digest,
        status,
        flags,
        players,
        teams,
        gk,
        pk,
        tk,
        reserved,
        *lengths,
    ) = HEADER.unpack_from(payload)
    # Matchless sessions have no normal lobby and cannot claim its standings.
    if protocol != 2 or status > 2 or flags & ~3 or reserved or not players:
        raise ValueError("Invalid normal session report header")
    if lengths[:3] != [
        players * 20,
        players * 16,
        (players + teams) * 4,
    ] or HEADER.size + sum(lengths) != len(payload):
        raise ValueError("Invalid section lengths")
    if hashlib.md5(payload[:8] + bytes(16) + payload[24:]).digest() != digest:
        raise ValueError("Invalid report checksum")

    offset = HEADER.size
    sections = []
    for length in lengths:
        sections.append(payload[offset : offset + length])
        offset += length
    roster, _, results, game, player, team = sections
    global_section = Section(game)
    values = global_section.values(gk)
    if global_section.offset != len(game):
        raise ValueError("Trailing game keys")
    player_values = Section(player).entities(players, pk)
    team_values = Section(team).entities(teams, tk)
    outcomes = [r for (r,) in struct.iter_unpack(">I", results)]
    relative = not flags & 2
    if relative and max(outcomes) > 5:
        raise ValueError("Invalid SCGameResult")
    members = {
        UUID(bytes=ccid): Player(tid, outcomes[i], player_values[i])
        for i, (ccid, tid) in enumerate(struct.iter_unpack(">16sI", roster))
    }
    if len(members) != players or connection not in members:
        raise ValueError("Missing or duplicate player")
    # Team results follow first appearance in the roster, not numerical order.
    team_ids = dict.fromkeys(member.team for member in members.values())
    if teams and len(team_ids) != teams:
        raise ValueError("Inconsistent team roster")
    team_results = dict(zip(team_ids, zip(outcomes[players:], team_values)))
    return Report(
        version, status, bool(flags & 1), relative, values, members, team_results
    )


# This adapter represents already decoded statistics in REST and persistent storage.
from pydantic import ConfigDict, TypeAdapter

report_model = TypeAdapter(
    Report,
    config=ConfigDict(
        ser_json_bytes="base64", val_json_bytes="base64", allow_inf_nan=False
    ),
)
