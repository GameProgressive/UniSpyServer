from typing import Literal

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request
from core.contracts.sce.svo import Command


class SVORequest(Request):
    data: Command
    listener: Literal["SVO", "SVOExtra"] = "SVO"

    def check(self) -> None:
        validate_packet(self.listener, self)
