from ..enums import GameServerStatus
from .base import (
    RequestBase,
)


class AvaliableRequest(RequestBase):
    pass


class ChallengeRequest(RequestBase):
    pass


class ClientMessageAckRequest(RequestBase):
    pass


class HeartbeatRequest(RequestBase):
    game_data: dict[str, str]
    status: GameServerStatus
    group_id: int | None
    game_name: str


class EchoRequest(RequestBase):
    pass


class KeepAliveRequest(RequestBase):
    pass
