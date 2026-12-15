from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as CNCOnlineResult


class CNCOnlineResponse(DataResponse):
    result: CNCOnlineResult
