from datetime import datetime
from typing import final

import core.contracts.base as core

from .base import ResultBase


@final
class AuthGameResult(ResultBase):
    session_key: str
    game_name: str


@final
class AuthPlayerResult(ResultBase):
    profile_id: int


@final
class GetPlayerDataResult(ResultBase):
    package: str = ""
    values: dict[str, int] | None = None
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


class StatisticsResult(core.ResultBase):
    page: dict | None
