from ..abstractions.contracts import ResponseBase
from . import results


class ArcadeResponse(ResponseBase):
    model = results.ArcadeResult
