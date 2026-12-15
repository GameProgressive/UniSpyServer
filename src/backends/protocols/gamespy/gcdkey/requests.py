from ipaddress import IPv4Address

from pydantic import field_validator

from backends.library.abstractions.contracts import RequestBase
from core.contracts.base import ClientInfo
from core.contracts.gcdkey.requests import Packet


class PacketRequest(RequestBase):
    data: Packet

    @field_validator("info")
    @classmethod
    def ipv4_only(cls, info: ClientInfo) -> ClientInfo:
        IPv4Address(info.client_ip)
        return info


from uuid import UUID

from pydantic import BaseModel


class ExpireRequest(BaseModel):
    server_id: UUID
