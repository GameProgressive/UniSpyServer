"""Local relay endpoints have no database, API or logging configuration."""

import asyncio
import logging
from typing import TypeVar
from uuid import NAMESPACE_URL, uuid5

from core.listener import LogWriter, ServerConfig
from frontends.library.abstractions.client import ClientBase
from frontends.library.abstractions.connections import ServerParams
from frontends.library.network.endpoint import EndpointConnection

from .abstractions import Participant
from .expiration import expired
from .participant import Participants

C = TypeVar("C", bound=ClientBase)


class TunnelConnection(EndpointConnection):
    """QUIC DATAGRAM frames carry the message kind and player role."""

    def send(self, data: object) -> None:
        if not isinstance(data, tuple) or len(data) != 3:
            raise TypeError("Expected kind, role and payload")
        self.write(*data)


def open_client(
    cls: type[C], name, remote, write, *, connection_type=EndpointConnection
) -> C:
    config = ServerConfig(
        protocol="relay",
        server_name=name,
        server_id=uuid5(NAMESPACE_URL, "unispy:relay:" + name),
        listening_address="127.0.0.1",
        listening_port=0,
    )
    params = ServerParams(config, cls, LogWriter(logging.getLogger(name)))
    client = connection_type(remote, params, write)._client
    assert isinstance(client, cls)
    return client


async def expire(entries, idle=120):
    while True:
        await asyncio.sleep(5)
        now = asyncio.get_running_loop().time()
        for role in expired(entries, now, lambda entry: entry.last + idle):
            entries.pop(role).close()


class Session[K, P: Participant](Participants[K, P]):
    def __init__(self, limit: int, ttl: float, now: float):
        super().__init__(limit)
        self.ttl = ttl
        self.touch(now)

    def touch(self, now: float) -> None:
        self.expires = now + self.ttl
