"""Role-specific config. An adapter never needs the game database config."""

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, FilePath, model_validator


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_default=True)
    mode: Literal["direct", "auto", "relay"]
    bind: str = "127.0.0.1"
    port: int = Field(default=4433, ge=1, le=65535)
    nat_port: int = Field(default=27901, ge=1, le=65535)
    qr_port: int = Field(default=27900, ge=1, le=65535)


class Player(Settings):
    server: str | None = None
    client_key: FilePath | None = None
    ca: FilePath | None = None

    @model_validator(mode="after")
    def validate_tunnel(self):
        if self.mode != "direct" and (not self.server or not self.client_key):
            raise ValueError("QUIC player requires server and client_key")
        return self


class Relay(Settings):
    cert: FilePath | None = None
    key: FilePath | None = None
    clients: list[FilePath] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_tunnel(self):
        if self.mode != "direct" and not (self.cert and self.key and self.clients):
            raise ValueError("QUIC backend requires cert, key and clients")
        return self


def load(schema):
    path = os.getenv("UNISPY_RELAY_CONFIG")
    if path is None:
        return schema(mode="direct")
    return schema.model_validate_json(Path(path).read_text(encoding="utf8"))


@asynccontextmanager
async def managed_relay():
    settings = load(Relay)
    if settings.mode == "direct":
        yield settings.mode if "UNISPY_RELAY_CONFIG" in os.environ else None
    else:
        from backends.relay.server import running

        async with running(settings):
            yield settings.mode
