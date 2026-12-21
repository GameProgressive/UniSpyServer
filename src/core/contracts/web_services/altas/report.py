"""Decoded statistics shared by adapters, scoring and storage."""

from typing import NamedTuple
from uuid import UUID
from pydantic import ConfigDict, TypeAdapter

MAX_REPORT = 1024 * 1024
type Values = dict[int, int | float | bytes]


class Player(NamedTuple):
    team: int
    result: int
    values: Values
    placements: dict[int, tuple[int, int]] | None = None


class Report(NamedTuple):
    version: int
    status: int
    authoritative: bool
    relative: bool
    values: Values
    players: dict[UUID, Player]
    teams: dict[int, tuple[int, Values]]


report_model = TypeAdapter(
    Report,
    config=ConfigDict(
        ser_json_bytes="base64", val_json_bytes="base64", allow_inf_nan=False
    ),
)
