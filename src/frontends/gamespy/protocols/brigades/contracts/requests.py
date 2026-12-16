import core.contracts.gamespy.brigades_requests as fnt

from ..abstractions.contracts import RequestBase


class BrigadesRequest(RequestBase):
    model = fnt.BrigadesRequest
