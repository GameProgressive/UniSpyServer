from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as SVOResult


class SVOResponse(DataResponse):
    result: SVOResult
