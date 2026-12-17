from backends.library.abstractions.contracts import DataResponse
from core.contracts.activision.tony_hawk_results import TonyHawkResult


class TonyHawkResponse(DataResponse):
    result: TonyHawkResult
