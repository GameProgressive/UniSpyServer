from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as TheaterResult


class TheaterResponse(DataResponse):
    result: TheaterResult
