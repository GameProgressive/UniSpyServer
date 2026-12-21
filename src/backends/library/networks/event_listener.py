import asyncio
import logging
from collections.abc import Callable

import anyio
from anyio.to_thread import run_sync
from fastapi import WebSocket, WebSocketDisconnect

from core.configs import CONFIG
from core.log_manager import GLOBAL_LOGGER

from .postgres_broker import PostgresBroker

logger = logging.getLogger(__name__)


async def forward_events(
    ws: WebSocket, channel: str, verify: Callable[[str], object]
) -> None:
    loop = asyncio.get_running_loop()
    stream = None
    wake = asyncio.Event()
    if ws.scope.get("event_ack"):
        from .replay import Stream

        stream = Stream(ws, channel)
        await run_sync(stream.register)
    queue: asyncio.Queue[str] = asyncio.Queue(maxsize=256)

    def enqueue(message: str) -> None:
        if stream:
            wake.set()
        elif not queue.full():
            queue.put_nowait(message)
        else:
            logger.warning("Event subscriber queue full")

    broker = PostgresBroker(
        channel,
        CONFIG.backend.postgresql.url,
        GLOBAL_LOGGER,
        lambda message: loop.call_soon_threadsafe(enqueue, message),
    )
    await run_sync(broker.subscribe)
    try:
        await ws.accept()
        if stream:
            return await stream.run(ws, wake, verify)
        async with anyio.create_task_group() as tasks:

            async def forward() -> None:
                try:
                    while True:
                        message = await queue.get()
                        try:
                            verify(message)
                        except ValueError:
                            continue
                        await ws.send_text(message)
                except (WebSocketDisconnect, OSError):
                    logger.warning("Event listener disconnected")
                finally:
                    tasks.cancel_scope.cancel()

            tasks.start_soon(forward)
            incoming = await ws.receive()
            if incoming["type"] == "websocket.receive":
                await ws.close(code=1008)
            tasks.cancel_scope.cancel()
    finally:
        with anyio.CancelScope(shield=True):
            await run_sync(broker.unsubscribe)
