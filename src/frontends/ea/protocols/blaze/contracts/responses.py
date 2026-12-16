from ..abstractions.contracts import ResponseBase
from . import results


class BlazeRedirectorResponse(ResponseBase):
    model = results.BlazeRedirectorResult
