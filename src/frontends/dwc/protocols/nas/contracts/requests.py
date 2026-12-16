import core.contracts.dwc.nas_requests as fnt

from ..abstractions.contracts import RequestBase


class NASRequest(RequestBase):
    model = fnt.NASRequest
