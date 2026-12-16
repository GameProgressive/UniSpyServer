import core.contracts.gamespy.bfmc_requests as fnt

from ..abstractions.contracts import RequestBase


class BFMCRequest(RequestBase):
    model = fnt.BFMCRequest
