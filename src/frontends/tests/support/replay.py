"""Replay captured packets through the same clients as the socket listeners."""

from socketserver import BaseRequestHandler
from uuid import uuid4

from core.configs import ServerConfig
from core.contracts.listeners import ENDPOINTS
from core.log_manager import GLOBAL_LOGGER
from frontends.deployments.registry import service_type
from frontends.library.abstractions.connections import ConnectionBase, ServerParams
from .command_contracts import SERVICES

ADAPTERS = {k for k, v in ENDPOINTS.items() if v.module not in SERVICES}


class ReplayConnection(ConnectionBase):
    def send(self, data):
        raise AssertionError("unexpected direct write")


def client_for(cls, name, packet, server_id=None):
    config = ServerConfig(
        server_id=server_id or uuid4(),
        server_name=name,
        listening_address="127.0.0.1",
        listening_port=1234,
    )
    handler = object.__new__(BaseRequestHandler)
    handler.client_address = (
        packet.client_ip,
        getattr(packet, "client_port", 0) or 1024,
    )
    return ReplayConnection(handler, ServerParams(config, cls, GLOBAL_LOGGER))._client


def dispatch(name, packet, send, *, channels=None):
    cls = service_type(name).protocol_client
    client = client_for(cls, name, packet)
    from frontends.library.transport.gateway import GatewayClient

    assert isinstance(client, GatewayClient)
    return client.dispatch_packet(packet, send, channels)


adapted = dispatch


def console(service, packet, post):
    from frontends.nintendo_wifi_connection.registry import service_type as service_for
    from frontends.nintendo_wifi_connection.transport import ConsoleClient

    client = client_for(service_for(service).protocol_client, service.value, packet)
    assert isinstance(client, ConsoleClient)
    return client.exchange(service, packet, post)
