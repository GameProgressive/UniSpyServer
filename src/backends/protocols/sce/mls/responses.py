from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as MLSResult


class MLSResponse(DataResponse):
    result: MLSResult
