from backends.library.abstractions.contracts import DataResponse
from core.contracts.gamespy.patch_tracking_results import PTResult


class PTResponse(DataResponse):
    result: PTResult
