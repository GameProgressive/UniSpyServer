from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as MUISResult


class MUISResponse(DataResponse):
    result: MUISResult
