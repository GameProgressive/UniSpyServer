from ..abstractions.contracts import ResponseBase
from . import results


class WiiConnect24Response(ResponseBase):
    model = results.WiiConnect24Result
