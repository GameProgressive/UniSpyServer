from typing import Literal

from core.contracts.gateway import FlatRequest, Message


class PatchCommand(Message):
    action: Literal["subscription", "download", "usage", "version"]
    uid: int | None = None
    email: str = ""
    game: str = ""
    file_id: int = 0
    product: int = 0
    version: str = ""
    dist: int = 0
    unique: str | None = None
    track: bool = False


class PTRequest(FlatRequest, PatchCommand):
    listener: Literal["PT"] = "PT"
