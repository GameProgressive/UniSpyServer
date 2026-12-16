import core.contracts.activision.th_requests as fnt

from ..abstractions.contracts import RequestBase


class TonyHawkRequest(RequestBase):
    model = fnt.TonyHawkRequest
