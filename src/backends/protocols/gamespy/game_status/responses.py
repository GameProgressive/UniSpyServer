from backends.library.abstractions.contracts import DataResponse
from core.contracts.game_status.results import (
    AuthGameResult,
    AuthPlayerResult,
    GetPlayerDataResult,
    GetProfileIdResult,
    SetPlayerDataResult,
)
from core.contracts.game_status.results import StatisticsResult as StatisticsResult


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


class StatisticsResponse(DataResponse):
    result: StatisticsResult
