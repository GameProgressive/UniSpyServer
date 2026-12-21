"""Decoded SCE-RT commands. Transport keys never cross the REST boundary."""

from pydantic import Field

import core.contracts.base as core
from core.contracts.gateway import Delivery, Message


class Application(Message):
    issued_token: str = ""
    grant_envelope: str = ""
    code: int = -1
    size: int = 0
    malformed: bool = False
    message_id: bytes = b""
    access: str = Field(default="", repr=False)
    key: str = Field(default="", repr=False)
    name: str = ""
    password: str = Field(default="", repr=False)
    game_password: bytes = Field(default=b"", repr=False)
    app: int = 0
    world: int = 0
    count: int = 0
    status: int = 0
    minimum: int = 0
    maximum: int = 0
    level: int = 0
    skill: int = 0
    rules: int = 0
    g1: int = 0
    g2: int = 0
    g3: int = 0
    host: int = 0
    attrs: int = 0
    page: int = 0
    limit: int = 0
    target: int = 0
    mode: int = 0
    mask: int = 0
    content: bytes = b""


class Command(Message):
    application: Application = Field(default_factory=Application)
    parameters: dict[str, str] | None = {}
    stats: dict | None = None
    oversized: bool = False
    operation: str
    tag: int = Field(default=-1, ge=-1, le=127)
    payload: bytes = Field(default=b"", repr=False, max_length=65536)
    version: int = Field(default=108, ge=0, le=65535)
    app_id: int = 0
    session_key: str = Field(default="", max_length=128, repr=False)
    access_key: str = Field(default="", max_length=128, repr=False)

    @property
    def code(self) -> int:
        if self.application.code >= 0:
            return self.application.code
        return (
            int.from_bytes(self.payload[:2], "little") if len(self.payload) >= 2 else -1
        )


class Record(Message):
    tag: int = Field(ge=0, le=127)
    payload: bytes = Field(max_length=8192, repr=False)


class RelaySource(Message):
    player_id: int = Field(ge=0, le=65535)
    peer_ip: str = ""


class Push(Delivery):
    source: RelaySource | None = None
    tag: int | None = Field(default=None, ge=0, le=127)


class Reply(Message, core.ResultBase):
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
