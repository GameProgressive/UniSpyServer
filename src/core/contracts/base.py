from typing import Generic, TypeVar

from pydantic import UUID4, BaseModel, ConfigDict, Field

from core.contracts.http_data import HttpData


class ClientInfo(BaseModel):
    server_id: UUID4
    client_ip: str
    client_port: int = Field(ge=1, le=65535)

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
