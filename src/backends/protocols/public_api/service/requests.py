from typing import Literal

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request
from core.contracts.web_command import WebCommand


class CatalogRequest(Request):
    data: WebCommand
    listener: Literal["PublicAPI"] = "PublicAPI"

    def check(self) -> None:
        validate_packet(self.listener, self)
