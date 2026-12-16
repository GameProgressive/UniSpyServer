import backends.library.abstractions.contracts as lib
import core.contracts.team17.content_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.Team17Request


class Team17Request(RequestBase):
    data: fnt.Team17Request

    def check(self) -> None:
        validate_packet(self.data.listener, self.data)
