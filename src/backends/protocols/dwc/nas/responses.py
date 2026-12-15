from backends.library.abstractions.contracts import DataResponse
from core.contracts.dwc.http import Response as NASResult


class NASResponse(DataResponse):
    result: NASResult
