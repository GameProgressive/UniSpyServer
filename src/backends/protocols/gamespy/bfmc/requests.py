import backends.library.abstractions.contracts as lib
import core.contracts.gamespy.bfmc_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.BFMCRequest


class BFMCRequest(RequestBase):
    data: fnt.BFMCRequest

    def check(self) -> None:
        validate_packet(self.data.listener, self.data)
