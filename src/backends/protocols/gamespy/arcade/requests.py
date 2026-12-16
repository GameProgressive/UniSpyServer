import backends.library.abstractions.contracts as lib
import core.contracts.gamespy.arcade_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.ArcadeRequest


class ArcadeRequest(RequestBase):
    data: fnt.ArcadeRequest

    def check(self) -> None:
        validate_packet(self.data.listener, self.data)
