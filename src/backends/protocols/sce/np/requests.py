from typing import Literal

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request


class NPRequest(Request):
    listener: Literal["NP", "NPUDP"] = "NP"

    def check(self) -> None:
        validate_packet(self.listener, self)
