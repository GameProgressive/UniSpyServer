import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter

from backends.library.networks.postgres_broker import PostgresBroker
from backends.library.networks.websocket_manager import WebsocketManager
from core.configs import CONFIG
from core.contracts.query_report.forwarding import ForwardedMessage
from core.log_manager import GLOBAL_LOGGER

logger = logging.getLogger("backend")
TOPIC = "master"


def forward_message(message: str):
    try:
        envelope = ForwardedMessage.model_validate_json(message)
        get_manager().broadcast(envelope, [str(envelope.target_server_id)])
    except (ValueError, RuntimeError):
        logger.exception("QR forwarding failed")


_manager: WebsocketManager | None = None
_broker: PostgresBroker | None = None


def get_manager() -> WebsocketManager:
    assert _manager
    return _manager


@asynccontextmanager
async def launch_brocker(_: APIRouter):
    global _manager, _broker
    _manager = WebsocketManager()
    _broker = PostgresBroker(
        TOPIC, CONFIG.backend.postgresql.url, GLOBAL_LOGGER, forward_message
    )
    _broker.subscribe()
    try:
        yield
    finally:
        _broker.unsubscribe()
