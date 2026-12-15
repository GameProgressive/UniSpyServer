import asyncio
import logging

from fastapi import WebSocket

from core.contracts.websocket import WebsocketMessage


class WebsocketManager:
    """Backend-to-frontend events only. HTTP carries application requests."""

    client_pool: dict[str, WebSocket]
    logger: logging.Logger
    loop: asyncio.AbstractEventLoop

    def __init__(self) -> None:
        self.client_pool = {}
        self.logger = logging.getLogger("backend")
        self.loop = asyncio.get_running_loop()

    def connect(self, ws: WebSocket, key: str):
        assert ws.client is not None
        self.client_pool[key] = ws

    def disconnect(self, ws: WebSocket, key: str):
        assert ws.client is not None
        if self.client_pool.get(key) is ws:
            del self.client_pool[key]

    def get_websocket(self, id: str) -> WebSocket | None:
        ws = self.client_pool.get(id)
        return ws

    def _broadcast(self, message: WebsocketMessage, wss: list[WebSocket]):
        self.logger.debug("Dispatching event to %d subscribers", len(wss))
        for ws in wss:
            asyncio.run_coroutine_threadsafe(
                ws.send_json(message.model_dump(mode="json")), self.loop
            )

    def broadcast(self, message: WebsocketMessage, server_ids: list[str] | None = None):
        """
        broadcast message
        """
        wss: list[WebSocket] = []
        if server_ids is None:
            wss = list(self.client_pool.values())
        else:
            for id in server_ids:
                ws = self.client_pool.get(str(id))
                if ws is not None:
                    wss.append(ws)

        self._broadcast(message, wss)

    async def accept_websocket(self, ws: WebSocket, key: str):
        """
        process websocket connection here
        """
        await ws.accept()
        self.connect(ws, key)
        try:
            # Ping and pong are handled by the transport. Any application data
            # violates the one-way subscription contract.
            if (await ws.receive())["type"] == "websocket.receive":
                await ws.close(code=1008)
        finally:
            self.disconnect(ws, key)
