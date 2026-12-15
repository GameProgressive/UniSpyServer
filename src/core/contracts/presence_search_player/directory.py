from pydantic import BaseModel
from .base import ResultBase


class Match(BaseModel):
    profile_id: int
    nick: str
    status: str
    code: int


class DirectoryResult(ResultBase):
    matches: list[Match] = []
    buddies: list[int] = []
    hidden: bool = False
