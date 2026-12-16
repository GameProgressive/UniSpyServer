from ..abstractions.contracts import ResponseBase
from . import results


class GameStats2Response(ResponseBase):
    model = results.GameStats2Result
