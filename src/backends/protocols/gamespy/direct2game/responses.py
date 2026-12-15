from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as Direct2GameResult


class Direct2GameResponse(DataResponse):
    result: Direct2GameResult
