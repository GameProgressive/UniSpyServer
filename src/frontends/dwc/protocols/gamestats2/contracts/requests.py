import core.contracts.dwc.gamestats2_requests as fnt

from ..abstractions.contracts import RequestBase


class GameStats2Request(RequestBase):
    model = fnt.GameStats2Request
