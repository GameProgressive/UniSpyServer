from typing import Literal

from pydantic import BaseModel

from core.contracts.gateway import Message

from .http import NintendoHttpResultBase


class Ranking(Message):
    ownerid: int
    rank: int
    time: int
    userdata: bytes


class Region(BaseModel):
    regionid: int
    regionname: str


class Ghost(BaseModel):
    profile_id: int
    course_id: int
    level: int
    raw_data_hex: str


class MKWRaceResult(NintendoHttpResultBase):
    modified: int | None = None
    media_type: str = ""
    distribution: (
        tuple[int, int, int, int | None, str, str, dict, bytes, bytes, bytes] | None
    ) = None
    command_name: str = ""
    outcome: Literal["ok", "invalid", "unavailable"] = "ok"
    rankings: list[Ranking] | None = None
    regions: list[Region] | None = None
    ghosts: list[Ghost] | None = None
    contestmessage: str = ""
    specialmessage: str = ""
