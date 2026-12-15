from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as NPResult


class NPResponse(DataResponse):
    result: NPResult
