from ..abstractions.contracts import ResponseBase
from . import results


class WAPPResponse(ResponseBase):
    model = results.WAPPResult
