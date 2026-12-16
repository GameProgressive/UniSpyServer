from ..abstractions.contracts import ResponseBase
from . import results


class PTResponse(ResponseBase):
    model = results.PTResult
