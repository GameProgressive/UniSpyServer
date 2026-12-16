import backends.library.abstractions.contracts as lib
import core.contracts.ea.blaze_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.BlazeRedirectorRequest


class BlazeRedirectorRequest(RequestBase):
    data: fnt.BlazeRedirectorRequest

    def check(self) -> None:
        validate_packet(self.data.listener, self.data)
