from pydantic import BaseModel

from .http import NintendoHttpResultBase


from core.contracts.gateway import Message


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
    distribution: (
        tuple[int, int, int, int | None, str, str, dict, bytes, bytes, bytes] | None
    ) = None
    command_name: str = ""
    code: int = 0
    rankings: list[Ranking] | None = None
    regions: list[Region] | None = None
    ghosts: list[Ghost] | None = None
    contestmessage: str = ""
    specialmessage: str = ""
