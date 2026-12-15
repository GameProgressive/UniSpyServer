from backends.library.abstractions.contracts import DataResponse
from core.contracts.dwc.http import Response as WAPPResult


class WAPPResponse(DataResponse):
    result: WAPPResult
