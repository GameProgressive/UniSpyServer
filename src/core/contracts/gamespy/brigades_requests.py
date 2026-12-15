from typing import Literal

from core.contracts.gateway import Request
from core.contracts.web_command import WebCommand


class BrigadesRequest(Request):
    command: WebCommand
    listener: Literal["Brigades"] = "Brigades"
