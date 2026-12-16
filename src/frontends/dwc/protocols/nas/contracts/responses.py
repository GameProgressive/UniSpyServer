from ..abstractions.contracts import ResponseBase
from . import results


class NASResponse(ResponseBase):
    model = results.NASResult
