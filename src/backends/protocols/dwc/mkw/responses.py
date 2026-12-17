from backends.library.abstractions.contracts import DataResponse
from core.contracts.dwc.mkw_results import MKWRaceResult


class MKWRaceResponse(DataResponse):
    result: MKWRaceResult
