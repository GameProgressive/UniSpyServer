from core.contracts.server_browser.v2.base import (
    AdHocRequestBase,
    RequestBase,
    ServerListUpdateOptionRequestBase,
)


class ServerListRequest(ServerListUpdateOptionRequestBase):
    pass


class ClientMessageRequest(RequestBase):
    game_server_ip: str
    game_server_port: int
    message: bytes


class ServerInfoRequest(AdHocRequestBase):
    pass
