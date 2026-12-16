import core.contracts.ea.mangler_requests as fnt

from ..abstractions.contracts import RequestBase


class CNCManglerRequest(RequestBase):
    model = fnt.CNCManglerRequest
