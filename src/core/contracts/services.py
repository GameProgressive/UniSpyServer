from uuid import UUID

from pydantic import BaseModel, ConfigDict

import core.configs as configs


class Empty(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Registration(Empty):
    config: configs.ServerConfig
    instance: UUID | None = None


class Removal(Empty):
    config: configs.ServerConfig
    instance: UUID


class Discovery(Empty):
    protocol: str | None = None
    name: str | None = None
    online: bool | None = None
    server_id: UUID | None = None
    server_name: str | None = None
