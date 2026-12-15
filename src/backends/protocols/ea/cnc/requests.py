import backends.library.abstractions.contracts as lib
import core.contracts.ea.cnc_requests as fnt
from backends.library.abstractions.rpc import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.CNCOnlineRequest


class CNCOnlineRequest(RequestBase):
    data: fnt.CNCOnlineRequest

    def check(self) -> None:
        validate_packet(self.data.listener, self.data)
