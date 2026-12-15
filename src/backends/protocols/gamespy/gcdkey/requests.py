from ipaddress import IPv4Address

from pydantic import field_validator

import backends.library.abstractions.contracts as lib
import core.contracts.base as core
import core.contracts.gcdkey.requests as fnt
import core.contracts.services as services


class RequestBase(lib.RequestBase):
    data: fnt.Packet | services.Empty


class PacketRequest(RequestBase):
    data: fnt.Packet

    @field_validator("info")
    @classmethod
    def ipv4_only(cls, info: core.ClientInfo) -> core.ClientInfo:
        IPv4Address(info.client_ip)
        return info


class ExpireRequest(RequestBase):
    data: services.Empty
