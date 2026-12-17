from backends.library.abstractions.contracts import DataResponse
from core.contracts.gamespy.arcade_results import ArcadeResult


class ArcadeResponse(DataResponse):
    result: ArcadeResult
