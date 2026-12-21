from pydantic import BaseModel, Field

from .base import RequestBase
from .enums import (
    AuthMethod,
    PersistStorageType,
)


class StatisticsRequest(BaseModel):
    game: str = Field(pattern=r"^[a-z0-9_-]{1,64}$")
    page: str
    category: int = Field(default=0, ge=0, le=3)
    pid: int = Field(default=0, ge=0, lt=2**31)


class AuthGameRequest(RequestBase):
    issued_token: str = ""
    game_name: str
    port: int | None
    local_id: int


class AuthPlayerRequest(RequestBase):
    auth_type: AuthMethod
    profile_id: int | None
    auth_token: str | None
    response: str | None
    cdkey_hash: str | None
    nick: str | None
    local_id: int


class GetPlayerDataRequest(RequestBase):
    game_name: str = ""
    profile_id: int
    storage_type: PersistStorageType
    data_index: int
    is_get_all_data: bool
    keys: list[str]
    local_id: int


class GetProfileIdRequest(RequestBase):
    nick: str
    key_hash: str
    local_id: int


class NewGameRequest(RequestBase):
    stream_id: str = ""
    game_name: str = ""
    is_client_local_storage_available: bool
    connection_id: int
    """
    client session key
    """
    session_key: str | None
    """
    game session key
    """


class SetPlayerDataRequest(RequestBase):
    """
    request have 2 different data type
    SetPersistData() data type is bytes
    SetPersistDataValues() data type is \\key\\value
    """

    profile_id: int
    data_index: int
    length: int
    local_id: int
    game_data: str
    is_key_value: bool
    storage_type: PersistStorageType


class Participant(BaseModel):
    slot: int = Field(ge=0, le=255)
    profile: int = Field(gt=0, lt=2**31)
    nick: str = Field(max_length=255)
    score: int
    combo: int
    time: int


class Match(BaseModel):
    players: list[Participant] = Field(max_length=256)
    categories: dict[str, int]
    event: int
    skip: bool
    capacity: int
    seconds: int
    standard: bool
    trick_attack: bool


class UpdateGameRequest(RequestBase):
    match: Match | None = None
    candidates: dict[str, str] = {}

    stream_id: str = ""
    game_name: str = ""
    session_key: str
    connection_id: int | None
    is_done: bool
    is_local_storage: bool = False
    game_data: str
