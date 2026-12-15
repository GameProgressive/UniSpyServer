from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as MASResult


class MASResponse(DataResponse):
    result: MASResult
