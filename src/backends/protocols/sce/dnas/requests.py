import backends.library.abstractions.contracts as lib
import core.contracts.sce.dnas_requests as fnt
from backends.library.abstractions.rpc import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.DNASRequest


class DNASRequest(RequestBase):
    data: fnt.DNASRequest

    def check(self) -> None:
        validate_packet(self.data.listener, self.data)
