from typing import Literal

from core.contracts.gateway import Request
from core.contracts.tonyhawk import Command


class TonyHawkRequest(Request):
    command: Command
    listener: Literal["TonyHawk"] = "TonyHawk"
