"""Validated UDP commands exchanged with the Keymaster backend."""

from typing import Annotated, Literal

from pydantic import Field

import core.contracts.base as core

UInt32 = Annotated[int, Field(ge=0, le=0xFFFFFFFF)]
Value = Annotated[str, Field(min_length=1, max_length=1024, pattern=r"^[^\\\x00]+$")]


class Command(core.RequestBase):
    # The original authentication frame is not needed in an HTTP request.
    raw_request: str = Field(default="", exclude=True)


class Auth(Command):
    command_name: Literal["auth"] = "auth"
    product_id: UInt32
    key_hash: str
    verified: bool
    next_challenge: Value
    challenge_id: UInt32
    user_ip: UInt32
    session_key: UInt32


class Disconnect(Command):
    command_name: Literal["disc"] = "disc"
    product_id: UInt32
    key_hash: str = Field(pattern=r"^[a-f0-9]{32}$")
    user_ip: UInt32


class Reauth(Command):
    command_name: Literal["uon", "un"]
    session_key: UInt32
    acknowledged: bool
    verified_key: str


class Unavailable(Command):
    command_name: Literal["uoff"] = "uoff"
    session_key: UInt32


class KeepAlive(Command):
    command_name: Literal["ka"] = "ka"


Packet = Annotated[
    Auth | Disconnect | Reauth | Unavailable | KeepAlive,
    Field(discriminator="command_name"),
]
