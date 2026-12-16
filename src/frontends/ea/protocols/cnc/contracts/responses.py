from ..abstractions.contracts import ResponseBase
from . import results


class CNCOnlineResponse(ResponseBase):
    model = results.CNCOnlineResult
