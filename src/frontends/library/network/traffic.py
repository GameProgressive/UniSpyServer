"""Associate backend calls with their originating client, including async tasks."""

import logging
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING

from core.listener import format_event

from ..abstractions.log_content import BackendLog

if TYPE_CHECKING:
    from ..abstractions.client import ClientBase

_current: ContextVar["ClientBase | None"] = ContextVar(
    "frontend_traffic_client", default=None
)


@contextmanager
def traffic_client(client):
    token = _current.set(client)
    try:
        yield
    finally:
        _current.reset(token)


def _emit(direction, url, status, payload):
    # Payloads can contain reusable account grants in nested game fields.
    message = BackendLog(f"[{url}] {status}")
    client = _current.get()
    if client is None:
        logging.getLogger("unispy").info(format_event(direction, message))
    elif direction == "upload":
        client.log_network_upload(message)
    else:
        client.log_network_fetch(message)


@contextmanager
def backend_exchange(url, payload):
    _emit("upload", url, "POST", payload)

    def received(response):
        _emit("fetch", url, response.status_code, response.content)

    try:
        yield received
    except Exception as exc:
        _emit("fetch", url, "ERROR", {"error": type(exc).__name__, "message": str(exc)})
        raise
