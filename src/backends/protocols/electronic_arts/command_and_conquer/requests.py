import backends.library.abstractions.contracts as lib
import core.contracts.electronic_arts.command_and_conquer_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.CNCOnlineRequest


class CNCOnlineRequest(RequestBase):
    data: fnt.CNCOnlineRequest

    def check(self) -> None:
        validate_packet(self.data.listener, self.data)
