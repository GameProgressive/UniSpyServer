import backends.library.abstractions.contracts as lib
import core.contracts.electronic_arts.crysis_2_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.Crysis2Request


class Crysis2Request(RequestBase):
    data: fnt.Crysis2Request

    def check(self) -> None:
        validate_packet(self.data.listener, self.data)
