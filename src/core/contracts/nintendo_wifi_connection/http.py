"""Binary-safe exchange between DWC listeners and the internal FastAPI service."""

from ipaddress import ip_address
from typing import Literal

from pydantic import Field, field_validator
from pydantic.json_schema import SkipJsonSchema

import core.contracts.base as core
from core.contracts.gateway import LegacyCommandMixin, Message

MAX_BODY = 16 * 1024**2
MAX_REPLY = 32 * 1024**2


class Request(Message):
    method: Literal["GET", "POST", "HEAD", "DELETE", "PUT", "TCP"]
    path: str = Field(pattern=r"^/[^?#\x00-\x20\x7f]*$", max_length=8192)
    query: str = Field(default="", max_length=65535, repr=False)
    client_ip: SkipJsonSchema[str] = Field(default="127.0.0.1", exclude=True)
    body: bytes = Field(default=b"", max_length=MAX_BODY, repr=False)

    @field_validator("client_ip")
    @classmethod
    def normalize_ip(cls, value: str) -> str:
        return str(ip_address(value))


class FlatRequest(LegacyCommandMixin, Request):
    """Nintendo requests with decoded fields next to the transport metadata."""


class NintendoHttpPayload(Message):
    status: int = Field(default=200, ge=200, le=599)
    body: bytes = Field(default=b"", max_length=MAX_REPLY, repr=False)


class NintendoHttpResultBase(NintendoHttpPayload, core.ResultBase):
    """Shared fields for typed backend results."""


class Response(NintendoHttpPayload):
    """Transport reply produced by a frontend codec."""
