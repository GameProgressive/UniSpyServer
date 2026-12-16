import core.contracts.sce.svo_requests as fnt

from ..abstractions.contracts import RequestBase


class SVORequest(RequestBase):
    model = fnt.SVORequest
