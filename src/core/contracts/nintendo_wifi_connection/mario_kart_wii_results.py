from pydantic import BaseModel

from .http import NintendoHttpResultBase


class Ranking(BaseModel):
    ownerid: int
    rank: int
    time: int
    userdata: str


class Region(BaseModel):
    regionid: int
    regionname: str


class Ghost(BaseModel):
    profile_id: int
    course_id: int
    level: int
    raw_data_hex: str


class MKWRaceResult(NintendoHttpResultBase):
    command_name: str = ""
    code: int = 0
    rankings: list[Ranking] | None = None
    regions: list[Region] | None = None
    ghosts: list[Ghost] | None = None
    contestmessage: str = ""
    specialmessage: str = ""
