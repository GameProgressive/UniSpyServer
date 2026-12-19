"""Operator-provisioned rooms. A transport key identifies exactly one seat."""

from ipaddress import IPv4Address
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, FilePath, model_validator


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_default=True)
    version: Literal[2]
    bind: IPv4Address = IPv4Address("127.0.0.1")
    port: int = Field(default=4433, ge=1, le=65535)


class Room(BaseModel):
    model_config = ConfigDict(extra="forbid")
    protocol: str = Field(pattern=r"^[a-z][a-z0-9_.-]{0,63}$")
    label: str = Field(min_length=1, max_length=256)
    clients: list[FilePath] = Field(min_length=2, max_length=64)


class Relay(Settings):
    rooms: list[Room] = Field(min_length=1, max_length=128)

    @model_validator(mode="after")
    def distinct_rooms(self):
        if len({(r.protocol, r.label) for r in self.rooms}) != len(self.rooms):
            raise ValueError("Duplicate protocol and room label")
        return self


class Player(Settings):
    server: str = Field(min_length=1)
    client_key: FilePath
    local_port: int = Field(ge=1, le=65535)
    game_port: int = Field(ge=1, le=65535)

    @model_validator(mode="after")
    def local_only(self):
        if not self.bind.is_loopback or self.local_port == self.game_port:
            raise ValueError("Use two distinct IPv4 loopback UDP ports")
        return self
