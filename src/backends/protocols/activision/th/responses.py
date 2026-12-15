from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as TonyHawkResult


class TonyHawkResponse(DataResponse):
    result: TonyHawkResult
