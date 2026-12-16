from ..abstractions.contracts import ResponseBase
from . import results


class NWMasterResponse(ResponseBase):
    model = results.NWMasterResult
