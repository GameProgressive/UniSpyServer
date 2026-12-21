from pydantic import BaseModel

from core.contracts.gateway import GatewayResultBase


class Download(BaseModel):
    description: str
    size: str
    mirrors: list[tuple[str, str]]


class PTResult(GatewayResultBase):
    action: str = "version"
    download: Download | None = None
    subscribed: bool | None = None
    title: str | None = None
    url: str = ""
    mandatory: bool = False
    file_id: int = 0
