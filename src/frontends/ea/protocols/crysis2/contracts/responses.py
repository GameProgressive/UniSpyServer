from ..abstractions.contracts import ResponseBase
from . import results


class Crysis2Response(ResponseBase):
    model = results.Crysis2Result
