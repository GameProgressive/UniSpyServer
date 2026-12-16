import core.contracts.base as core
from core.contracts.query_report.game_server_info import (
    GameServerInfo,
)
from core.contracts.server_browser.v2.enums import (
    CommandName,
    GameServerFlags,
    ServerListUpdateOption,
)

QUERY_REPORT_DEFAULT_PORT: int = 6500


class RequestBase(core.RequestBase):
    request_length: int
    raw_request: bytes
    command_name: CommandName


class ResultBase(core.ResultBase):
    pass


class ServerListUpdateOptionRequestBase(RequestBase):
    request_version: int
    protocol_version: int
    encoding_version: int
    game_version: int
    query_options: int | None = None
    dev_game_name: str
    game_name: str
    client_challenge: str
    update_option: ServerListUpdateOption
    keys: list[str]
    filter: str | None
    source_ip: str | None
    max_servers: int | None


class ServerListUpdateOptionResultBase(ResultBase):
    client_remote_ip: str
    flag: GameServerFlags
    game_secret_key: str
    keys: list[str]


class AdHocResultBase(ResultBase):
    game_server_info: GameServerInfo


class AdHocRequestBase(RequestBase):
    game_server_public_ip: str
    game_server_public_port: int
