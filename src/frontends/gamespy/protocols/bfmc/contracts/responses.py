from ..abstractions.contracts import ResponseBase
from . import results


class BFMCResponse(ResponseBase):
    model = results.BFMCResult
