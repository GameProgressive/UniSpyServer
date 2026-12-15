from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as BFMCResult


class BFMCResponse(DataResponse):
    result: BFMCResult
