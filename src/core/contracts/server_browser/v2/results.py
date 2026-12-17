from uuid import UUID

from core.contracts.query_report.game_server_info import (
    GameServerInfo,
)
from core.contracts.query_report.peer_room_info import (
    PeerRoomInfo,
)

from .base import (
    AdHocResultBase,
    ResultBase,
    ServerListUpdateOptionResultBase,
)
from .enums import (
    DataKeyType,
    GameServerFlags,
)


class ServerInfoResult(AdHocResultBase):
    pass


class P2PGroupRoomListResult(ServerListUpdateOptionResultBase):
    peer_room_info: list[PeerRoomInfo]


class ServerMainListResult(ServerListUpdateOptionResultBase):
    servers_info: list[GameServerInfo]
    flag: GameServerFlags = GameServerFlags.HAS_KEYS_FLAG


class ServerFullInfoListResult(ServerListUpdateOptionResultBase):
    servers_info: list[GameServerInfo]
    flag: GameServerFlags = GameServerFlags.HAS_FULL_RULES_FLAG


class ClientMessage(ResultBase):
    sb_sender_id: UUID
    natneg_message: str
    server_info: GameServerInfo


# Default SDK field order used by both the field declaration and delta encoder.
PUSH_KEYS = (
    ("country", DataKeyType.STRING),
    ("gamemode", DataKeyType.STRING),
    ("gametype", DataKeyType.STRING),
    ("gamever", DataKeyType.STRING),
    ("hostname", DataKeyType.STRING),
    ("mapname", DataKeyType.STRING),
    ("maxplayers", DataKeyType.BYTE),
    ("numplayers", DataKeyType.BYTE),
    ("password", DataKeyType.BYTE),
)


class PushKeysResult(ResultBase):
    keys: tuple[tuple[str, DataKeyType], ...] = PUSH_KEYS
