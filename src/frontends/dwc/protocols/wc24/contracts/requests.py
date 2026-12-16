import core.contracts.dwc.wc24_requests as fnt

from ..abstractions.contracts import RequestBase


class WiiConnect24Request(RequestBase):
    model = fnt.WiiConnect24Request
