from typing import Literal

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request
from core.contracts.sce.dnas import Lookup


class DNASRequest(Request):
    data: Lookup
    listener: Literal["DNAS"] = "DNAS"

    def check(self) -> None:
        validate_packet(self.listener, self)
