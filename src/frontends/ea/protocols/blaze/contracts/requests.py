import core.contracts.ea.blaze_requests as fnt

from ..abstractions.contracts import RequestBase


class BlazeRedirectorRequest(RequestBase):
    model = fnt.BlazeRedirectorRequest
