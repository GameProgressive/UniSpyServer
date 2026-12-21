from ..listing import Listing
from .base import (
    RequestBase,
)
from .enums import (
    ServerStatus,
)


class HeartbeatPreRequest(RequestBase):
    """
    heartbeat do not have final command
    \\heartbeat\\26900\\gamename\\gmtest
    """

    game_port: int
    game_name: str
    status: ServerStatus


class LegacyHeartbeatRequest(RequestBase):
    listing: Listing | None = None
    """
    heartbeat ack request is start with gamename:
    \\gamename\\gmtest\\gamever\\2.00\\location\\1\\hostname\\GameMaster Arena Server\\hostport\\25000\\mapname\\gmtmap1\\gametype\\arena\\numplayers\\4\\maxplayers\\32\\gamemode\\openplaying\\timelimit\\40\\fraglimit\\0\\teamplay\\1\\rankedserver\\1\\player_0\\Joe Player\\frags_0\\25\\deaths_0\\6\\skill_0\\272\\ping_0\\119\\team_0\\\\player_1\\L33t 0n3\\frags_1\\12\\deaths_1\\24\\skill_1\\136\\ping_1\\98\\team_1\\\\player_2\\Raptor\\frags_2\\11\\deaths_2\\26\\skill_2\\44\\ping_2\\445\\team_2\\Blue\\player_3\\Gr81\\frags_3\\23\\deaths_3\\18\\skill_3\\173\\ping_3\\129\\team_3\\Red\\final\\\\queryid\\2.1
    """

    query_id: str
    game_name: str
    group_id: int | None
    host_name: str
    host_port: int
