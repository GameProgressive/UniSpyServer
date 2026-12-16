import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter

from backends.library.networks.postgres_broker import PostgresBroker
from backends.library.networks.websocket_manager import WebsocketManager
from core.configs import CONFIG
from core.log_manager import GLOBAL_LOGGER

from .handlers import ClientMessageHandler
from .requests import ClientMessageRequest

logger = logging.getLogger("backend")


def handle_natneg_message(message: str):
    try:
        request = ClientMessageRequest.model_validate_json(message)
        handler = ClientMessageHandler(request)
        handler.handle()
    except Exception as e:
        logger.error(str(e))


_manager: WebsocketManager | None = None
_broker: PostgresBroker | None = None


def get_manager() -> WebsocketManager:
    assert _manager
    return _manager


def get_broker() -> PostgresBroker:
    assert _broker
    return _broker


@asynccontextmanager
async def launch_brocker(_: APIRouter):
    global _manager, _broker
    _manager = WebsocketManager()
    _broker = PostgresBroker(
        "master", CONFIG.backend.postgresql.url, GLOBAL_LOGGER, handle_natneg_message
    )
    _broker.subscribe()
    try:
        yield
    finally:
        _broker.unsubscribe()
