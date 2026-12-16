"""Verified observations supplied by the authenticated relay listener."""

from ipaddress import IPv4Address

from pydantic import BaseModel, ConfigDict, Field

import core.contracts.base as core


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
