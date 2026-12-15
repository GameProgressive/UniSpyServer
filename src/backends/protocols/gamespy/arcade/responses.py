from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as ArcadeResult


class ArcadeResponse(DataResponse):
    result: ArcadeResult
