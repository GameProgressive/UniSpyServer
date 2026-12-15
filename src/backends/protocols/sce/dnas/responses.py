from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as DNASResult


class DNASResponse(DataResponse):
    result: DNASResult
