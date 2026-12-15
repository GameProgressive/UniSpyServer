from typing import Literal

from core.contracts.arcade import ArcadeFields
from core.contracts.gateway import Request


class ArcadeRequest(Request):
    command: ArcadeFields
    listener: Literal["Arcade"] = "Arcade"
