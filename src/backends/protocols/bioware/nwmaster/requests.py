from typing import Literal

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request


class NWMasterRequest(Request):
    listener: Literal["NWMaster"] = "NWMaster"

    def check(self) -> None:
        validate_packet(self.listener, self)
