"""Internal DNAS lookup and authorization contracts."""

from typing import Literal

from pydantic import Field

from core.contracts.gateway import GatewayResultBase, Message

CONNECT = (bytes.fromhex("01180000"), bytes.fromhex("01080000"))
OTHERS = (
    bytes.fromhex("01188001"),
    bytes.fromhex("01080001"),
    bytes.fromhex("01088008"),
)


class Lookup(Message):
    kind: bytes = Field(default=b"", max_length=4)
    title_id: str = Field(default="", pattern=r"^(?:[0-9a-f]{16})?$")
    title: bytes = Field(default=b"", max_length=8)
    challenge: bytes = Field(default=b"", max_length=32, repr=False)
    token_hash: bytes = Field(default=b"", max_length=32, repr=False)
    fingerprint: str = Field(default="", pattern=r"^(?:[0-9a-f]{7})?$")
    can_generate: bool = False
    sealed_key: bytes = Field(default=b"", max_length=8192, repr=False)
    token_prefix: str = Field(default="", max_length=1)


class DNASResult(GatewayResultBase):
    layout: Literal["plain", "connect", "template", "follow"] = "plain"
    token_prefix: str = Field(default="", max_length=1)
    sealed_key: bytes = Field(default=b"", max_length=8192, repr=False)
