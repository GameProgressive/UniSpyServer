from ..abstractions.contracts import ResponseBase
from . import results


class Team17Response(ResponseBase):
    model = results.Team17Result
