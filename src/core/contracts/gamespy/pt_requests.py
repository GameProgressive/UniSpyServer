from typing import Literal

from core.contracts.gateway import Request
from core.contracts.web_command import WebCommand


class PTRequest(Request):
    command: WebCommand
    listener: Literal["PT"] = "PT"
