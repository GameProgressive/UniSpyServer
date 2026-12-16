import core.contracts.gamespy.arcade_requests as fnt

from ..abstractions.contracts import RequestBase


class ArcadeRequest(RequestBase):
    model = fnt.ArcadeRequest
