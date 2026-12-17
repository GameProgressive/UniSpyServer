from ipaddress import IPv4Address
from typing import Literal

from pydantic import BaseModel, Field

import core.contracts.base as core

from . import requests as fnt

REAUTH_SECONDS = 5

Failure = Literal[
    "Invalid CD Key", "Bad Response", "Invalid authentication", "CD Key in use"
]


class Reply(BaseModel):
    ip: IPv4Address
    port: int = Field(ge=1, le=65535)
    key_hash: str = Field(pattern=r"^(?:[a-f0-9]{32})?$")
    session_key: fnt.UInt32
    error: Failure | None = None
    challenge: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")


class PacketResult(core.ResultBase):
    reply: Reply | None


class ExpireResult(core.ResultBase):
    replies: list[Reply]
