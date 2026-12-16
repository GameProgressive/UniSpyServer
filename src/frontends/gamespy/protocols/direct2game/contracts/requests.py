import core.contracts.gamespy.direct2game_requests as fnt

from ..abstractions.contracts import RequestBase


class Direct2GameRequest(RequestBase):
    model = fnt.Direct2GameRequest
