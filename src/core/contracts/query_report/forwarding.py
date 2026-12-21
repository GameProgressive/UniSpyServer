"""Opaque payload and routing metadata for a registered QR listener."""

from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ForwardedMessage(BaseModel):
    model_config = ConfigDict(
        extra="forbid", ser_json_bytes="base64", val_json_bytes="base64"
    )
    sender_server_id: UUID
    target_server_id: UUID
    target_ip: str
    target_port: int = Field(ge=1, le=65535)
    registration: str
    message: bytes = Field(max_length=65496, repr=False)
