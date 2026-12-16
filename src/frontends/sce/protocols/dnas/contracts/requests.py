import core.contracts.sce.dnas_requests as fnt

from ..abstractions.contracts import RequestBase


class DNASRequest(RequestBase):
    model = fnt.DNASRequest
