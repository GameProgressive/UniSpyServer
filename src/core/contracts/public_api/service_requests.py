from typing import Literal

from core.contracts.gateway import Request
from core.contracts.web_command import WebCommand


class CatalogRequest(Request):
    command: WebCommand
    listener: Literal["PublicAPI"] = "PublicAPI"
