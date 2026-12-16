import backends.library.abstractions.contracts as lib
import core.contracts.activision.th_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.TonyHawkRequest


class TonyHawkRequest(RequestBase):
    data: fnt.TonyHawkRequest

    def check(self) -> None:
        validate_packet(self.data.listener, self.data)
