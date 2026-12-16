from ..abstractions.contracts import ResponseBase
from . import results


class DLS1Response(ResponseBase):
    model = results.DLS1Result
