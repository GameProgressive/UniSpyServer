from typing import Literal

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request
from core.contracts.web_command import WebCommand


class Crysis2Request(Request):
    data: WebCommand
    listener: Literal["Crysis2"] = "Crysis2"

    def check(self) -> None:
        validate_packet(self.listener, self)
