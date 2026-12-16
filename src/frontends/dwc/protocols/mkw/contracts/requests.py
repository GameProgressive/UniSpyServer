import core.contracts.dwc.mkw_requests as fnt

from ..abstractions.contracts import RequestBase


class MKWRaceRequest(RequestBase):
    model = fnt.MKWRaceRequest
