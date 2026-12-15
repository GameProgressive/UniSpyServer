from typing import Literal

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request


class BFMCRequest(Request):
    listener: Literal["BFMC"] = "BFMC"

    def check(self) -> None:
        validate_packet(self.listener, self)
