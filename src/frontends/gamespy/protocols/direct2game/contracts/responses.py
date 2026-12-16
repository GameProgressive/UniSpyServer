from ..abstractions.contracts import ResponseBase
from . import results


class Direct2GameResponse(ResponseBase):
    model = results.Direct2GameResult
