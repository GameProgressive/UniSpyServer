import core.contracts.dwc.wapp_requests as fnt

from ..abstractions.contracts import RequestBase


class WAPPRequest(RequestBase):
    model = fnt.WAPPRequest
