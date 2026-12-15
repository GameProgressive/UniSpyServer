from typing import Literal

from backends.library.abstractions.rpc import validate_packet
from core.contracts.ea.packets import Observation
from core.contracts.gateway import Request


class CNCManglerRequest(Request):
    data: Observation
    listener: Literal["CNCMangler"] = "CNCMangler"

    def check(self) -> None:
        validate_packet(self.listener, self)
