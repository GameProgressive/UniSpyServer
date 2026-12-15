from typing import Literal

from core.contracts.gateway import Request


class Team17Request(Request):
    listener: Literal["Team17"] = "Team17"
