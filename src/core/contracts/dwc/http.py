"""Binary-safe exchange between DWC listeners and the internal FastAPI service."""

import re
from ipaddress import ip_address
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_BODY = 16 * 1024**2
MAX_REPLY = 32 * 1024**2
_HEADER_NAME = re.compile(r"[!#$%&'*+\-.^_\x60|~0-9A-Za-z]+")


class _Message(BaseModel):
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


class Request(_Message):
    method: Literal["GET", "POST", "HEAD", "DELETE", "PUT", "TCP"]
    path: str = Field(pattern=r"^/[^?#\x00-\x20\x7f]*$", max_length=8192)
    query: str = Field(default="", max_length=65535, repr=False)
    client_ip: str = "127.0.0.1"
    body: bytes = Field(default=b"", max_length=MAX_BODY, repr=False)

    @field_validator("client_ip")
    @classmethod
    def normalize_ip(cls, value: str) -> str:
        return str(ip_address(value))


class Response(_Message):
    status: int = Field(default=200, ge=200, le=599)
    body: bytes = Field(default=b"", max_length=MAX_REPLY, repr=False)
