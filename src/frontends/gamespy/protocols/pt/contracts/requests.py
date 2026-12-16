import core.contracts.gamespy.pt_requests as fnt

from ..abstractions.contracts import RequestBase


class PTRequest(RequestBase):
    model = fnt.PTRequest
