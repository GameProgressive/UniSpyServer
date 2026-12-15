from typing import Literal

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request
from core.contracts.nwmaster import Command


class NWMasterRequest(Request):
    data: Command
    listener: Literal["NWMaster"] = "NWMaster"

    def check(self) -> None:
        validate_packet(self.listener, self)
