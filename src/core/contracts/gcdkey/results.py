from ipaddress import IPv4Address
from typing import Literal

from pydantic import BaseModel, Field

from core.contracts.base import ResultBase
from core.contracts.gcdkey.requests import UInt32

REAUTH_SECONDS = 5

Failure = Literal[
    "Invalid CD Key", "Bad Response", "Invalid authentication", "CD Key in use"
]


class Reply(BaseModel):
    ip: IPv4Address
    port: int = Field(ge=1, le=65535)
    key_hash: str = Field(pattern=r"^(?:[a-f0-9]{32})?$")
    session_key: UInt32
    error: Failure | None = None
    challenge: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")


class PacketResult(ResultBase):
    reply: Reply | None
