from typing import Generic, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .http_data import HttpData


class ClientInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    server_id: UUID
    frontend_id: UUID | None = None
    dpop_proof: str | None = Field(default=None, repr=False, max_length=4096)
    frontend_token: str | None = Field(default=None, repr=False, max_length=8192)
    instance_id: UUID | None = None
    connection_id: UUID | None = None
    login_request_id: UUID | None = None
    continuation: str | None = Field(default=None, repr=False, max_length=512)
    client_session_id: UUID | None = None
    client_session_token: str | None = Field(default=None, repr=False, max_length=256)
    authenticator: str | None = Field(default=None, repr=False, max_length=64)
    client_ip: str
    client_port: int = Field(ge=1, le=65535)

    @field_validator("client_ip")
    @classmethod
    def validate_address(cls, value: str) -> str:
        from ipaddress import ip_address

        return str(ip_address(value))

    @property
    def ip_addr(self) -> str:
        return f"{self.client_ip}:{self.client_port}"


Raw = TypeVar("Raw", bound=bytes | str | HttpData)
Command = TypeVar("Command", bound=object)


class RequestBase(BaseModel, Generic[Raw, Command]):
    model_config = ConfigDict(
        json_encoders={bytes: lambda value: value.decode("ascii", "backslashreplace")}
    )
    command_name: Command
    raw_request: Raw


class ResultBase(BaseModel):
    pass
