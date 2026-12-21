from typing import Literal

from core.contracts.gateway import Message


class Redirect(Message):
    pass


class Observation(Message):
    multiple: bool


class Ladder(Message):
    operation: Literal["asset", "report", "noop"] = "noop"
    asset_key: str = ""
    names: list[str] = []
    report: bytes | None = None
