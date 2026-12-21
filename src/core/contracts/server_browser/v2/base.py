from typing import Literal

from pydantic import BaseModel, Field

import core.contracts.base as core
from core.contracts.query_report.game_server_info import (
    GameServerInfo,
)

from .enums import (
    CommandName,
    GameServerFlags,
)

QUERY_REPORT_DEFAULT_PORT: int = 6500


class RequestBase(core.RequestBase):
    request_length: int
    raw_request: bytes
    command_name: CommandName


class ResultBase(core.ResultBase):
    pass


class Comparison(BaseModel):
    field: str = Field(max_length=2048)
    op: Literal["eq", "ne", "lt", "gt", "le", "ge", "like"]
    value: str = Field(max_length=2048)
    literal: bool
    mask: int | None = None
    countries: list[str] | None = Field(default=None, max_length=676)
    exclude_countries: bool = False


type Condition = Comparison | Literal["and", "or"]


class ServerListUpdateOptionRequestBase(RequestBase):
    request_version: int
    protocol_version: int
    encoding_version: int
    game_version: int
    query_options: int | None = None
    dev_game_name: str
    game_name: str
    extra_keys: list[str] = Field(default_factory=list, max_length=16)
    keys: list[str]
    country_fields: dict[str, dict[str, str]] = Field(
        default_factory=dict, max_length=677
    )
    conditions: list[Condition] = Field(default_factory=list, max_length=128)
    source_ip: str | None
    max_servers: int | None


class ServerListUpdateOptionResultBase(ResultBase):
    client_remote_ip: str
    flag: GameServerFlags
    keys: list[str]


class AdHocResultBase(ResultBase):
    game_server_info: GameServerInfo


class AdHocRequestBase(RequestBase):
    game_server_public_ip: str
    game_server_public_port: int
