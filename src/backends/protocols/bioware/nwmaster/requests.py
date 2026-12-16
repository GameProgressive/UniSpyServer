import backends.library.abstractions.contracts as lib
import core.contracts.bioware.nwmaster_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.NWMasterRequest


class NWMasterRequest(RequestBase):
    data: fnt.NWMasterRequest

    def check(self) -> None:
        validate_packet(self.data.listener, self.data)
