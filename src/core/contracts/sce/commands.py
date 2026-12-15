"""Decoded SCE-RT commands. Transport keys never cross the RPC boundary."""

from pydantic import Field

from core.contracts.base import ResultBase
from core.contracts.gateway import Delivery, Message


class Command(Message):
    operation: str
    tag: int = Field(default=-1, ge=-1, le=127)
    payload: bytes = Field(default=b"", repr=False, max_length=65536)
    version: int = Field(default=108, ge=0, le=65535)
    app_id: int = 0
    session_key: str = Field(default="", max_length=128, repr=False)
    access_key: str = Field(default="", max_length=128, repr=False)

    @property
    def code(self) -> int:
        return (
            int.from_bytes(self.payload[:2], "little") if len(self.payload) >= 2 else -1
        )


class Record(Message):
    tag: int = Field(ge=0, le=127)
    payload: bytes = Field(max_length=8192, repr=False)


class Push(Delivery):
    tag: int | None = Field(default=None, ge=0, le=127)


class Reply(Message, ResultBase):
    status: int = 200
    body: bytes = Field(default=b"", repr=False)
    close: bool = False
    deliveries: list[Push] = Field(default_factory=list, max_length=4096)
    records: list[Record] = Field(default_factory=list, repr=False)

    client_index: int = 0
    count: int = 1


def identify_tcp(
    method: str, data: Command, actions: dict[int, str], tags: dict[int, str]
) -> str | None:
    if method in ("OPEN", "CLOSE", "TICK") and data.tag == -1 and not data.payload:
        return {"OPEN": "Connect", "CLOSE": "Disconnect", "TICK": "KeepAlive"}[method]
    if method != "TCP" or len(data.payload) > 8192:
        return None
    if data.tag == 11:
        return actions.get(data.code)
    return tags.get(data.tag)


def record(tag: int, payload: bytes) -> Record:
    return Record(tag=tag, payload=payload)
