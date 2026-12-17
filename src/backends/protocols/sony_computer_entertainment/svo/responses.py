from backends.library.abstractions.contracts import DataResponse
from core.contracts.sony_computer_entertainment.svo_results import SVOResult


class SVOResponse(DataResponse):
    result: SVOResult
