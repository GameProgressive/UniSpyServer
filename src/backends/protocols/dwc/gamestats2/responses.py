from backends.library.abstractions.contracts import DataResponse
from core.contracts.dwc.http import Response as GameStats2Result


class GameStats2Response(DataResponse):
    result: GameStats2Result
