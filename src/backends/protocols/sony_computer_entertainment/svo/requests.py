import backends.library.abstractions.contracts as lib
import core.contracts.sony_computer_entertainment.svo_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.SVORequest


class SVORequest(RequestBase):
    data: fnt.SVORequest

    def check(self) -> None:
        validate_packet(self.data.listener, self.data)
