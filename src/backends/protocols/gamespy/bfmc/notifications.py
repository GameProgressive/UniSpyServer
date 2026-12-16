"""Forward committed clan updates to connected GPCM frontends via PostgreSQL."""

import asyncio
import hmac
import logging

import anyio
from fastapi import WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from backends.library.networks.postgres_broker import PostgresBroker
from core.configs import CONFIG
from core.contracts.presence_connection_manager.clan import (
    ClanNotice,
    authorization,
    enabled,
)
from core.log_manager import GLOBAL_LOGGER

from . import data as storage
from .statistics import namespace

_CHANNEL = "unispy:bfmc:clans"
logger = logging.getLogger(__name__)


def notify(db: Session, actor: int, targets: list[int], message: str) -> None:
    if not targets or not enabled():
        return
    ns = namespace()
    blocked = set(storage.select_black_list(db, {"actor": actor, "ns": ns}))
    recipients = [pid for pid in targets if pid not in blocked]
    if not recipients:
        return
    data = ClanNotice(
        sender=actor, namespace=ns, recipients=recipients, message=message
    ).signed()
    PostgresBroker.publish_in(db, _CHANNEL, data)


async def listen(ws: WebSocket) -> None:
    try:
        auth = ws.headers.getlist("authorization")
        ok = (
            enabled()
            and len(auth) == 1
            and hmac.compare_digest(auth[0].encode(), authorization().encode())
        )
    except ValueError:
        ok = False
    if not ok:
        await ws.close(code=1008)
        return

    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[str] = asyncio.Queue(maxsize=256)

    def enqueue(message: str) -> None:
        if not queue.full():
            queue.put_nowait(message)
        else:
            logger.warning("BFMC subscriber queue full")

    broker = PostgresBroker(
        _CHANNEL,
        CONFIG.backend.postgresql.url,
        GLOBAL_LOGGER,
        lambda message: loop.call_soon_threadsafe(enqueue, message),
    )
    await anyio.to_thread.run_sync(broker.subscribe)
    try:
        await ws.accept()
        async with anyio.create_task_group() as tasks:

            async def forward() -> None:
                try:
                    while True:
                        message = await queue.get()
                        try:
                            ClanNotice.verified(message)
                        except ValueError:
                            continue
                        await ws.send_text(message)
                except (WebSocketDisconnect, OSError):
                    logger.warning("BFMC listener disconnected")
                finally:
                    tasks.cancel_scope.cancel()

            tasks.start_soon(forward)
            incoming = await ws.receive()
            if incoming["type"] == "websocket.receive":
                await ws.close(code=1008)
            tasks.cancel_scope.cancel()
    finally:
        with anyio.CancelScope(shield=True):
            await anyio.to_thread.run_sync(broker.unsubscribe)
