"""Signed resolver payloads shared by GameSpy and partner identity services."""

import secrets
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator

_U32 = Annotated[int, Field(ge=0, le=0xFFFFFFFF)]
_Nonce = Annotated[str, Field(min_length=1, pattern=r"\S")]


class ResolveRequest(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)

    authtoken: str = Field(repr=False, min_length=1, max_length=255)
    nonce: _Nonce = Field(default_factory=lambda: secrets.token_hex(16))
    partnerid: _U32 | None = None
    namespaceid: _U32 | None = None

    @field_validator("authtoken")
    @classmethod
    def valid_token(cls, value: str) -> str:
        raw = value.encode("utf-8")
        if len(raw) >= 256 or any(b < 32 or b == 127 for b in raw):
            raise ValueError("invalid partner token")
        return value


class ResolveResponse(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", hide_input_in_errors=True)

    nonce: _Nonce
    token_hash: str = Field(pattern=r"^[a-f0-9]{64}$", repr=False)
    partnerid: _U32
    namespaceid: _U32
    partner_account_key: str = Field(min_length=1, repr=False)
    partner_profile_key: str | None = Field(default=None, repr=False)
    uniquenick: str | None = Field(default=None, repr=False)
    nick: str | None = Field(default=None, repr=False)
    email: str | None = Field(default=None, repr=False)
    firstname: str | None = Field(default=None, repr=False)
    lastname: str | None = Field(default=None, repr=False)
    partner_challenge: str = Field(min_length=1, repr=False)
    expires_at: int = Field(ge=-(1 << 63), lt=1 << 63)

    @field_validator("partner_account_key", "partner_profile_key", "partner_challenge")
    @classmethod
    def nonblank_identifier(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("empty partner identifier")
        return value
