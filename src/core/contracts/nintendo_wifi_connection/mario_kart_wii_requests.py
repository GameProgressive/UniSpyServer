from pydantic import BaseModel, Field

from core.contracts.gateway import Message

from . import http


class Score(Message):
    course_id: int = Field(ge=0, le=0xFFFFFFFF)
    time_ms: int = Field(gt=0, le=0xFFFFFFFF)
    player: bytes = Field(min_length=80, max_length=80, repr=False)


class RaceCommand(BaseModel):
    event_alias: int = 0
    command_name: str = ""
    malformed: bool = False
    invalid_fields: bool = False
    game_id: int = Field(default=0, ge=0, le=0xFFFFFFFF)
    region_id: int = Field(default=0, ge=0, le=0xFFFFFFFF)
    course_id: int = Field(default=0, ge=0, le=0xFFFFFFFF)
    profile_id: int = Field(default=0, ge=0, le=0xFFFFFFFF)
    score_mode: int = Field(default=0, ge=0, le=1)
    file_id: int = Field(default=0, ge=0, le=0xFFFFFFFF)
    score: int = Field(default=0, ge=0, le=0xFFFFFFFF)
    scores: list[Score] = Field(default_factory=list, max_length=256)


class MKWRaceRequest(http.FlatRequest, RaceCommand):
    download: tuple[str, str, str, str] | None = None
    asset: bytes | None = None
    invalid_publication: bool = False
    asset_key: str = ""
    filters: dict[str, str] = {}
    pass
