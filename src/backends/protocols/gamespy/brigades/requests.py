import backends.library.abstractions.contracts as lib
import core.contracts.gamespy.brigades_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.BrigadesRequest


class BrigadesRequest(RequestBase):
    data: fnt.BrigadesRequest

    def check(self) -> None:
        validate_packet(self.data.listener, self.data)
