from ..abstractions.contracts import ResponseBase
from . import results


class MKWRaceResponse(ResponseBase):
    model = results.MKWRaceResult
