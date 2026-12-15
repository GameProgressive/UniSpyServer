from typing import Literal

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request
from core.contracts.web_command import WebCommand


class BrigadesRequest(Request):
    data: WebCommand
    listener: Literal["Brigades"] = "Brigades"

    def check(self) -> None:
        validate_packet(self.listener, self)
