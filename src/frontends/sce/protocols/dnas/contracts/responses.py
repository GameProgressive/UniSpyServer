from ..abstractions.contracts import ResponseBase
from . import results


class DNASResponse(ResponseBase):
    model = results.DNASResult
