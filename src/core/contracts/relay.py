"""Wire contracts shared by relay clients and the node's control API."""

from ipaddress import IPv4Address
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.settings import runtime_options

from . import base as core

Address = tuple[str, int]


def address(value: str) -> Address:
    host, _, port = value.rpartition(":")
    ip = IPv4Address(host)
    if (
        ip.is_multicast
        or ip.is_unspecified
        or int(ip) == 0xFFFFFFFF
        or not port.isascii()
        or not port.isdecimal()
        or not 1 <= int(port) <= 65535
    ):
        raise ValueError("Expected a unicast IPv4 endpoint")
    return str(ip), int(port)


def token() -> str:
    value = runtime_options.get("UNISPY_URS_API_TOKEN", "")
    if not (
        len(value) >= 32
        and value.isascii()
        and value.isprintable()
        and " " not in value
    ):
        raise ValueError("Set UNISPY_URS_API_TOKEN (32+ characters)")
    return value


class CreateRelay(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    kind: Literal["natneg", "peerchat", "pair", "room"]
    protocol: str = Field(default="gamespy", pattern=r"^[a-z][a-z0-9_.-]{0,63}$")
    label: str | None = Field(default=None, min_length=1, max_length=256)
    reuse_label: bool = False
    preferred_region: str | None = Field(default=None, max_length=64)
    local_only: bool = False
    ttl_secs: int | None = Field(default=None, ge=1, le=86400)
    max_participants: int | None = Field(default=None, ge=1, le=64)
    participants: list[str] = Field(default_factory=list, max_length=64)

    @model_validator(mode="after")
    def validate_protocol(self):
        if self.kind in ("natneg", "peerchat") and self.protocol != "gamespy":
            raise ValueError("GameSpy compatibility modes require protocol=gamespy")
        return self

    @property
    def is_pair(self) -> bool:
        return self.kind in ("pair", "natneg")


class AddParticipant(BaseModel):
    model_config = ConfigDict(extra="forbid")
    participant: str


class AllocationResult(core.ResultBase):
    address: tuple[int, str, int] | None
