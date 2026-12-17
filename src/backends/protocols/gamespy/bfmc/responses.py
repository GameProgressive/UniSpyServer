from backends.library.abstractions.contracts import DataResponse
from core.contracts.gamespy.bfmc_results import BFMCResult


class BFMCResponse(DataResponse):
    result: BFMCResult
