from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


from .enums import GameServerStatus

NESSESARY_KEYS: list[str] = ["gamename", "hostname", "hostport"]


class GameServerInfo(BaseModel):
    server_id: UUID
    host_ip_address: str
    instant_key: str
    game_name: str
    query_report_port: int

    update_time: datetime
    status: GameServerStatus
    country_code: str | None = None
    data: dict[str, str]
