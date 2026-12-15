from typing import Literal

from core.contracts.gateway import Request
from core.contracts.web_command import WebCommand


class Direct2GameRequest(Request):
    command: WebCommand
    listener: Literal["Direct2Game"] = "Direct2Game"
