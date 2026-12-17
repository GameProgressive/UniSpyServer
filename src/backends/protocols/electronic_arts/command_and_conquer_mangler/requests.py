import backends.library.abstractions.contracts as lib
import core.contracts.electronic_arts.command_and_conquer_mangler_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.CNCManglerRequest


class CNCManglerRequest(RequestBase):
    data: fnt.CNCManglerRequest

    def check(self) -> None:
        validate_packet(self.data.listener, self.data)
