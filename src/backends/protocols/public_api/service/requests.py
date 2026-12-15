from typing import Literal

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request


class CatalogRequest(Request):
    listener: Literal["PublicAPI"] = "PublicAPI"

    def check(self) -> None:
        validate_packet(self.listener, self)
