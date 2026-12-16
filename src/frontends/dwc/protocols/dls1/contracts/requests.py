import core.contracts.dwc.dls1_requests as fnt

from ..abstractions.contracts import RequestBase


class DLS1Request(RequestBase):
    model = fnt.DLS1Request
