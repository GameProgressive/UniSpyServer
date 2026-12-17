"""Role-specific config. An adapter never needs the game database config."""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, FilePath, model_validator

from core.settings import listeners, runtime_options


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_default=True)

    @model_validator(mode="before")
    @classmethod
    def drop_legacy_tls_paths(cls, data):
        if isinstance(data, dict):
            return {k: v for k, v in data.items() if k not in ("cert", "key", "ca")}
        return data

    mode: Literal["direct", "auto", "relay"]
    bind: str = "127.0.0.1"
    port: int = Field(
        default_factory=lambda: listeners["QUICRelay"].listening_port, ge=1, le=65535
    )
    nat_port: int = Field(
        default_factory=lambda: listeners["NatNegotiation"].listening_port,
        ge=1,
        le=65535,
    )
    qr_port: int = Field(
        default_factory=lambda: listeners["QueryReport"].listening_port, ge=1, le=65535
    )


class Player(Settings):
    server: str | None = None
    client_key: FilePath | None = None

    @model_validator(mode="after")
    def validate_tunnel(self):
        if self.mode != "direct" and (not self.server or not self.client_key):
            raise ValueError("QUIC player requires server and client_key")
        return self


class Relay(Settings):
    bind: str = Field(default_factory=lambda: listeners["QUICRelay"].listening_address)
    clients: list[FilePath] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_tunnel(self):
        if self.mode != "direct" and not self.clients:
            raise ValueError("QUIC relay requires clients")
        return self


def load(schema):
    path = runtime_options.get("UNISPY_RELAY_CONFIG")
    if path is None:
        return schema(mode="direct")
    return schema.model_validate_json(Path(path).read_text(encoding="utf8"))
