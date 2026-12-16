from ..abstractions.contracts import ResponseBase
from . import results


class CNCManglerResponse(ResponseBase):
    model = results.CNCManglerResult
