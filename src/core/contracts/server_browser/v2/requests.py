from pydantic import ConfigDict, Field

from .base import (
    AdHocRequestBase,
    RequestBase,
    ServerListUpdateOptionRequestBase,
)


class ServerListRequest(ServerListUpdateOptionRequestBase):
    channels: dict[int, tuple[str, str]] = Field(default_factory=dict)


class ClientMessageRequest(RequestBase):
    model_config = ConfigDict(
        ser_json_bytes="base64", val_json_bytes="base64", json_encoders={}
    )
    game_server_ip: str
    game_server_port: int = Field(ge=1, le=65535)
    message: bytes = Field(max_length=65496, repr=False)


class ServerInfoRequest(AdHocRequestBase):
    pass
