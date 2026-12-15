from datetime import datetime
from typing import final

from core.contracts.game_status.base import ResultBase


@final
class AuthGameResult(ResultBase):
    session_key: str
    game_name: str


@final
class AuthPlayerResult(ResultBase):
    profile_id: int


@final
class GetPlayerDataResult(ResultBase):
    data: str
    profile_id: int
    modified: datetime


@final
class GetProfileIdResult(ResultBase):
    profile_id: int


@final
class SetPlayerDataResult(ResultBase):
    profile_id: int
    modified: datetime
