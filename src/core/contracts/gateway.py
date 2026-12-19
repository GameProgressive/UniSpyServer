"""Binary-safe REST between public listeners and trusted protocol handlers."""

import re
from ipaddress import ip_address

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from pydantic.json_schema import SkipJsonSchema

from . import base as core

MAX_BYTES = 64 * 1024**2
_HEADER_NAME = re.compile(r"[!#$%&'*+\-.^_\x60|~0-9A-Za-z]+")


class Message(BaseModel):
    model_config = ConfigDict(
        extra="forbid", ser_json_bytes="base64", val_json_bytes="base64"
    )
    headers: dict[str, str] = Field(default_factory=dict, repr=False, max_length=100)

    @field_validator("headers")
    @classmethod
    def safe_headers(cls, headers: dict[str, str]) -> dict[str, str]:
        for name, value in headers.items():
            if not _HEADER_NAME.fullmatch(name) or not re.fullmatch(
                r"[\t\x20-\x7e\x80-\xff]*", value
            ):
                raise ValueError("Malformed header")
        return headers


class Request(Message):
    method: str = Field(
        pattern=r"^(GET|HEAD|PUT|PATCH|DELETE|OPTIONS|POST|OPEN|TCP|UDP|TICK|CLOSE)$"
    )
    path: str = Field(default="/", pattern=r"^/[^?#\x00-\x20\x7f]*$", max_length=8192)
    query: str = Field(default="", max_length=65535, repr=False)
    client_ip: SkipJsonSchema[str] = Field(default="127.0.0.1", exclude=True)
    client_port: SkipJsonSchema[int] = Field(default=0, ge=0, le=65535, exclude=True)
    server_ip: str = "127.0.0.1"
    server_port: int = Field(default=0, ge=0, le=65535)
    connection_id: str = Field(default="", max_length=128)
    body: bytes = Field(default=b"", max_length=MAX_BYTES, repr=False)

    @field_validator("client_ip", "server_ip")
    @classmethod
    def normalize_ip(cls, value: str) -> str:
        return str(ip_address(value))


class LegacyCommandMixin:
    """A gateway request whose decoded fields share the transport's data object."""

    @model_validator(mode="before")
    @classmethod
    def accept_legacy_command(cls, value):
        if not isinstance(value, dict) or "command" not in value:
            return value
        fields = value.copy()
        command = fields.pop("command")
        if isinstance(command, BaseModel):
            command = command.model_dump()
        if not isinstance(command, dict):
            raise ValueError("Expected a command object")
        # Legacy Message models also emitted an unused headers dictionary.
        decoded = command.copy()
        decoded.pop("headers", None)
        metadata = set(Request.model_fields) | {"listener"}
        if fields.keys() - metadata or decoded.keys() & metadata:
            raise ValueError("Cannot mix nested commands and flat request fields")
        return {**fields, **decoded}


class FlatRequest(LegacyCommandMixin, Request):
    """Transport and decoded fields in a single data object."""


class Delivery(BaseModel):
    """Either a connection handle, or a literal peer IP and two UDP ports."""

    model_config = ConfigDict(
        extra="forbid", ser_json_bytes="base64", val_json_bytes="base64"
    )
    connection_id: str = Field(default="", max_length=128)
    host: str = ""
    port: int = Field(default=0, ge=0, le=65535)
    source_port: int = Field(default=0, ge=0, le=65535)
    body: bytes = Field(default=b"", max_length=MAX_BYTES, repr=False)
    close: bool = False

    @field_validator("host")
    @classmethod
    def literal_host(cls, value: str) -> str:
        return str(ip_address(value)) if value else ""


class GatewayPayload(Message):
    status: int = Field(default=200, ge=200, le=599)
    body: bytes = Field(default=b"", max_length=MAX_BYTES, repr=False)
    close: bool = False
    deliveries: list[Delivery] = Field(
        default_factory=list, max_length=4096, repr=False
    )
    cookies: list[str] = Field(default_factory=list, max_length=64, repr=False)

    @field_validator("cookies")
    @classmethod
    def safe_cookies(cls, values: list[str]) -> list[str]:
        for value in values:
            if not re.fullmatch(r"[\x20-\x7e]{1,8192}", value):
                raise ValueError("Malformed response cookie")
        return values


class GatewayResultBase(GatewayPayload, core.ResultBase):
    """Shared fields for typed backend results."""


class Response(GatewayPayload):
    """Transport reply produced by a frontend codec."""
