"""Validated operator settings for a single SSL Edge listener."""

import os
import re
from collections.abc import Mapping
from ipaddress import ip_address
from typing import Annotated, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    FilePath,
    PositiveInt,
    field_validator,
    model_validator,
)

type Address = tuple[str, Annotated[int, Field(gt=0, le=65535)]]
type IdentityFiles = tuple[FilePath, FilePath]

_PREFIX = "UNISPY_SSL_EDGE_"
_DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


def hostname(name: str) -> str:
    host = name.lower().removesuffix(".")
    if len(host) > 253 or not all(
        _DNS_LABEL.fullmatch(label) for label in host.split(".")
    ):
        raise ValueError("Expected a DNS hostname")
    return host


def _address(value: str) -> tuple[str, str]:
    host, _, port = value.rpartition(":")
    if host.startswith("[") and host.endswith("]"):
        if ip_address(host[1:-1]).version != 6:
            raise ValueError("Brackets require IPv6")
        host = host[1:-1]
    elif ":" in host:
        raise ValueError("Enclose IPv6 in brackets")
    if not port.isascii() or not port.isdecimal():
        raise ValueError("Expected host:port")
    return host, port


def _host_certs(value: str) -> dict[str, tuple[str, str]]:
    result = {}
    for entry in value.split(","):
        name, _, files = entry.partition("=")
        cert, _, key = files.partition(":")
        host = hostname(name.strip())
        if not cert.strip() or not key.strip() or host in result:
            raise ValueError("Expected a unique host=cert:key entry")
        result[host] = (cert.strip(), key.strip())
    return result


class EdgeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    bind_addr: Address = ("0.0.0.0", 443)
    upstream_addr: Address = ("127.0.0.1", 80)
    sce_dnas_upstream_addr: Address | None = None
    upstream_proxy_protocol: bool = False
    allow_legacy: bool = False
    default_identity: IdentityFiles | None = None
    modern_identity: IdentityFiles | None = None
    modern_host_certs: dict[str, IdentityFiles] = Field(default_factory=dict)
    host_certs: dict[str, IdentityFiles] = Field(default_factory=dict)
    tls_record_identity: IdentityFiles | None = None
    nds_identity: IdentityFiles | None = None
    sce_dnas_identity: IdentityFiles | None = None
    gamespy_identity: IdentityFiles | None = None

    max_http_bytes: PositiveInt = 16 * 1024 * 1024
    max_connections: PositiveInt = 128
    client_hello_timeout_secs: PositiveInt = 5
    handshake_timeout_secs: PositiveInt = 10
    upstream_connect_timeout_secs: PositiveInt = 5
    idle_timeout_secs: PositiveInt = 60
    write_timeout_secs: PositiveInt = 30
    drain_grace_secs: PositiveInt = 30

    @field_validator("bind_addr")
    @classmethod
    def validate_bind(cls, addr: Address) -> Address:
        return str(ip_address(addr[0])), addr[1]

    @field_validator("upstream_addr", "sce_dnas_upstream_addr")
    @classmethod
    def validate_target(cls, addr: Address | None) -> Address | None:
        if addr is None:
            return None
        try:
            parsed = ip_address(addr[0])
        except ValueError:
            return hostname(addr[0]), addr[1]
        if parsed.is_unspecified:
            raise ValueError("A wildcard cannot serve as an upstream")
        return str(parsed), addr[1]

    @model_validator(mode="after")
    def check_identity(self) -> Self:
        if self.allow_legacy and self.default_identity is None:
            raise ValueError("Legacy clients require a default certificate and key")
        if not (
            self.modern_identity or self.default_identity or self.modern_host_certs
        ):
            raise ValueError("SSL Edge requires a certificate and private key")
        return self

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> Self:
        source = os.environ if env is None else env
        settings = {}
        for field in cls.model_fields:
            if field.endswith("_identity"):
                name = (
                    ""
                    if field == "default_identity"
                    else field.removesuffix("identity").upper()
                )
                cert = source.get(_PREFIX + name + "CERT_FILE", "").strip()
                key = source.get(_PREFIX + name + "KEY_FILE", "").strip()
                if bool(cert) != bool(key):
                    raise ValueError(
                        f"{name}CERT_FILE and {name}KEY_FILE must be supplied together"
                    )
                if cert:
                    settings[field] = (cert, key)
                continue
            key = _PREFIX + field.upper()
            value = source.get(key, "").strip()
            if not value:
                continue
            if field.endswith("_addr"):
                settings[field] = _address(value)
            elif field.endswith("host_certs"):
                settings[field] = _host_certs(value)
            else:
                settings[field] = value
        return cls.model_validate(settings)
