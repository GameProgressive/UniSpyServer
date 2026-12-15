from backends.library.abstractions.contracts import DataResponse
from core.contracts.dwc.http import Response as MKWRaceResult


class MKWRaceResponse(DataResponse):
    result: MKWRaceResult
