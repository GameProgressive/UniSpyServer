import backends.library.abstractions.contracts as lib
import core.contracts.sony_computer_entertainment.dynamic_network_authentication_system_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.DNASRequest


class DNASRequest(RequestBase):
    data: fnt.DNASRequest

    def check(self) -> None:
        validate_packet(self.data.listener, self.data)
