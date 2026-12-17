from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as PTResult


class PTResponse(DataResponse):
    result: PTResult
