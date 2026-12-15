from uuid import UUID

from core.contracts.query_report.enums import GameServerStatus
from core.contracts.query_report.v2.base import (
    RequestBase,
)

PREFIX = bytes([0x09, 0x00, 0x00, 0x00, 0x00])

POSTFIX = bytes([0x00])


class AvaliableRequest(RequestBase):
    pass


class ChallengeRequest(RequestBase):
    pass


class ClientMessageAckRequest(RequestBase):
    pass


class ClientMessageRequest(RequestBase):
    server_browser_sender_id: UUID
    natneg_message: bytes
    target_ip_address: str
    target_port: int
    message_key: int

    @property
    def cookie(self) -> int:
        return int.from_bytes(self.natneg_message[6:10], "little")

    @property
    def target_ip_endpoint(self) -> str:
        return f"{self.target_ip_address}:{self.target_port}"


class HeartbeatRequest(RequestBase):
    game_data: dict[str, str]
    status: GameServerStatus
    group_id: int | None
    game_name: str


class EchoRequest(RequestBase):
    pass


class KeepAliveRequest(RequestBase):
    pass
