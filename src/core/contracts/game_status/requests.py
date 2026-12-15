from typing import Any

from pydantic import BaseModel, Field

from core.contracts.game_status.base import RequestBase
from core.contracts.game_status.enums import (
    AuthMethod,
    PersistStorageType,
)
from core.contracts.game_status.exceptions import GSException


class StatisticsRequest(BaseModel):
    game: str = Field(pattern=r"^[a-z0-9_-]{1,64}$")
    page: str = Field(pattern=r"^[a-z0-9_]{1,64}\.(asp|txt)$")
    pid: str = Field(default="", max_length=128)


class AuthGameRequest(RequestBase):
    service_challenge: str = ""
    game_name: str
    response: str | None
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
    challenge: str | None
    connection_id: int
    """
    client session key
    """
    session_key: str | None
    """
    game session key
    """

    def model_post_init(self, context: Any) -> None:
        super().model_post_init(context)
        if self.challenge is None and self.session_key is None:
            raise GSException("Authentication info missing")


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


class UpdateGameRequest(RequestBase):
    fields: dict[str, str] | None = None
    stream_id: str = ""
    game_name: str = ""
    session_key: str
    connection_id: int | None
    is_done: bool
    is_local_storage: bool = False
    game_data: str
