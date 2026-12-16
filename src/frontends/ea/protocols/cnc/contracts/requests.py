import core.contracts.ea.cnc_requests as fnt

from ..abstractions.contracts import RequestBase


class CNCOnlineRequest(RequestBase):
    model = fnt.CNCOnlineRequest
