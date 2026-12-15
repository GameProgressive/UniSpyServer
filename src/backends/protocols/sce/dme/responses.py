from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as DMEResult


class DMEResponse(DataResponse):
    result: DMEResult
