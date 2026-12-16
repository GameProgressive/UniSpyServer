from ..abstractions.contracts import ResponseBase
from . import results


class BrigadesResponse(ResponseBase):
    model = results.BrigadesResult
