from typing import Literal

from core.contracts.gateway import Request
from core.contracts.web_command import WebCommand


class Crysis2Request(Request):
    command: WebCommand
    listener: Literal["Crysis2"] = "Crysis2"
