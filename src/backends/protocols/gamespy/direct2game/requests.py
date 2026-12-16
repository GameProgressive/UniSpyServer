import backends.library.abstractions.contracts as lib
import core.contracts.gamespy.direct2game_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.Direct2GameRequest


class Direct2GameRequest(RequestBase):
    data: fnt.Direct2GameRequest

    def check(self) -> None:
        validate_packet(self.data.listener, self.data)
