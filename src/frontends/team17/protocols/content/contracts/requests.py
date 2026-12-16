import core.contracts.team17.content_requests as fnt

from ..abstractions.contracts import RequestBase


class Team17Request(RequestBase):
    model = fnt.Team17Request
