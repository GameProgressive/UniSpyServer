from backends.library.abstractions.contracts import DataResponse
from core.contracts.gamespy.direct2game_results import Direct2GameResult


class Direct2GameResponse(DataResponse):
    result: Direct2GameResult
