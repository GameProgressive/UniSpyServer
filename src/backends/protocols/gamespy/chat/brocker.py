from contextlib import asynccontextmanager

from fastapi import APIRouter

from backends.library.networks.postgres_broker import PostgresBroker
from backends.library.networks.websocket_manager import WebsocketManager
from core.configs import CONFIG
from core.log_manager import GLOBAL_LOGGER


def handle_client_message(message: str):
    from .handlers import MessageBroadcastHandler

    MessageBroadcastHandler.handler_global_message(message)


_manager: WebsocketManager | None = None
_brocker: PostgresBroker | None = None


def get_manager() -> WebsocketManager:
    assert _manager
    return _manager


def get_brocker() -> PostgresBroker:
    assert _brocker
    return _brocker


@asynccontextmanager
async def launch_brocker(_: APIRouter):
    global _manager
    _manager = WebsocketManager()
    global _brocker
    _brocker = PostgresBroker(
        "chat", CONFIG.backend.postgresql.url, GLOBAL_LOGGER, handle_client_message
    )
    _brocker.subscribe()
    try:
        yield
    finally:
        _brocker.unsubscribe()
