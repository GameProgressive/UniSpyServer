from backends.library.abstractions.contracts import DataResponse
from core.contracts.game_status.results import (
    AuthGameResult,
    AuthPlayerResult,
    GetPlayerDataResult,
    GetProfileIdResult,
    SetPlayerDataResult,
)


class AuthGameResponse(DataResponse):
    result: AuthGameResult


class AuthPlayerResponse(DataResponse):
    result: AuthPlayerResult


class GetPlayerDataResponse(DataResponse):
    result: GetPlayerDataResult


class GetProfileIdResponse(DataResponse):
    result: GetProfileIdResult


class SetPlayerDataResponse(DataResponse):
    result: SetPlayerDataResult


from backends.library.abstractions.contracts import DataResponse
from core.contracts.base import ResultBase


class StatisticsResult(ResultBase):
    text: str | None


class StatisticsResponse(DataResponse):
    result: StatisticsResult
