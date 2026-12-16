from ..abstractions.contracts import ResponseBase
from . import results


class TonyHawkResponse(ResponseBase):
    model = results.TonyHawkResult
