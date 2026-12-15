from core.contracts.query_report.game_server_info import (
    GameServerInfo,
)
from core.contracts.query_report.peer_room_info import (
    PeerRoomInfo,
)
from core.contracts.server_browser.v1.base import (
    ResultBase,
)


class ServerInfoResult(ResultBase):
    servers: list[GameServerInfo]


class ServerListCompressResult(ResultBase):
    servers: list[GameServerInfo]


class GroupListResult(ResultBase):
    peer_rooms: list[PeerRoomInfo]
