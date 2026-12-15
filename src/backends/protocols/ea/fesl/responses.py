from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as FESLResult


class FESLResponse(DataResponse):
    result: FESLResult
