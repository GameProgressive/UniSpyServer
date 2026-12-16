import core.contracts.ea.crysis2_requests as fnt

from ..abstractions.contracts import RequestBase


class Crysis2Request(RequestBase):
    model = fnt.Crysis2Request
