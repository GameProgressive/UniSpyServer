from typing import Literal

from core.contracts.gateway import Request
from core.contracts.web_command import WebCommand


class AccountWebRequest(Request):
    command: WebCommand
    listener: Literal["AccountWeb"] = "AccountWeb"
