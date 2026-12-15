from typing import Literal

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request


class DNASRequest(Request):
    listener: Literal["DNAS"] = "DNAS"

    def check(self) -> None:
        validate_packet(self.listener, self)
