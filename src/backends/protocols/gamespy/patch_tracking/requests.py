import backends.library.abstractions.contracts as lib
import core.contracts.gamespy.patch_tracking_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.PTRequest


class PTRequest(RequestBase):
    data: fnt.PTRequest

    def check(self) -> None:
        validate_packet(self.data.listener, self.data)
