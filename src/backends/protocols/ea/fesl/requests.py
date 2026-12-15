from typing import Literal

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request


class FESLRequest(Request):
    listener: Literal["FESL", "FESLServer"] = "FESL"

    def check(self) -> None:
        validate_packet(self.listener, self)
