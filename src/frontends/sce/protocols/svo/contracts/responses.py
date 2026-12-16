from ..abstractions.contracts import ResponseBase
from . import results


class SVOResponse(ResponseBase):
    model = results.SVOResult
