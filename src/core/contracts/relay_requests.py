"""Verified observations supplied by the trusted relay listener."""

from ipaddress import IPv4Address
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from . import base as core
from .relay import CreateRelay


class Endpoint(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ip: IPv4Address
    port: int = Field(ge=1, le=65535)
    generation: str = Field(pattern="^[a-f0-9]{32}$")
    identity: str = Field(pattern="^[a-f0-9]{64}$")
    ready: bool
    consent: bool


class PathRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session: int = Field(ge=0, le=0xFFFFFFFF)
    peers: tuple[Endpoint, Endpoint]
    certificate_hash: str = Field(pattern="^[a-f0-9]{64}$")


class PathResult(core.ResultBase):
    grant: str = Field(default="", repr=False, pattern="^([a-f0-9]{64})?$")


SessionId = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]


class LeaseCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["open", "join", "renew", "close"]
    sessions: list[SessionId] = Field(min_length=1, max_length=128)
    allocation: CreateRelay | None = None
    participant: str | None = Field(default=None, max_length=21)


class LeaseResult(core.ResultBase):
    durations: dict[str, int] = Field(default_factory=dict)
    capacity: int = 0
    packets_per_second: int = Field(default=10000, ge=1, le=2**40)
    bytes_per_second: int = Field(default=10 * 1024**2, ge=1, le=2**40)
