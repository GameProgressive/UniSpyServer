"""Local relay endpoints have no database, API or logging configuration."""

import logging
from typing import TypeVar
from uuid import NAMESPACE_URL, uuid5

from core.listener import LogWriter, ServerConfig
from frontends.library.abstractions.client import ClientBase
from frontends.library.abstractions.connections import ServerParams
from frontends.library.network.endpoint import EndpointConnection

C = TypeVar("C", bound=ClientBase)


def open_client(cls: type[C], name, remote, write) -> C:
    config = ServerConfig(
        protocol="relay",
        server_name=name,
        server_id=uuid5(NAMESPACE_URL, "unispy:relay:" + name),
        listening_address="127.0.0.1",
        listening_port=0,
    )
    params = ServerParams(config, cls, LogWriter(logging.getLogger(name)))
    client = EndpointConnection(remote, params, write)._client
    assert isinstance(client, cls)
    return client
