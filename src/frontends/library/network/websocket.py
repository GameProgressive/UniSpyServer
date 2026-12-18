import threading

from websockets.exceptions import WebSocketException
from websockets.sync.client import connect
from websockets.sync.connection import Connection

from core.broker import BrockerBase
from core.contracts.websocket import WebsocketMessage as WebsocketMessage

from .frontend_token import grant


class WebSocketListener(BrockerBase):
    additional_headers: dict[str, str] | None = None
    _subscriber: Connection | None = None

    def subscribe(self):
        if self.is_started:
            return
        self._stop = threading.Event()
        self._subscriber = None
        self._thread = threading.Thread(target=self._listen)
        self._thread.start()
        self.is_started = True

    @property
    def ip_port(self) -> str:
        subscriber = self._subscriber
        if subscriber is None:
            raise ValueError("websocket disconnected")
        name = subscriber.socket.getsockname()
        return f"{name[0]}:{name[1]}"

    def _listen(self):
        delay = 1
        while not self._stop.is_set():
            try:
                headers = grant.headers(self.url, self.additional_headers)
                with connect(
                    self.url,
                    open_timeout=3,
                    close_timeout=2,
                    additional_headers=headers or None,
                    **({"ssl": grant.context, "proxy": None} if grant.context else {}),
                ) as ws:
                    self._subscriber = ws
                    delay = 1
                    while not self._stop.is_set():
                        if headers != grant.headers(self.url, self.additional_headers):
                            break
                        try:
                            message = ws.recv(timeout=1)
                        except TimeoutError:
                            continue
                        try:
                            if isinstance(message, str):
                                self.receive_message(message)
                        except Exception as exc:
                            self._logger.warn(
                                f"Websocket callback failed: {type(exc).__name__}"
                            )
            except (OSError, WebSocketException, EOFError) as exc:
                if not self._stop.is_set():
                    self._logger.warn(f"Websocket disconnected: {type(exc).__name__}")
            finally:
                self._subscriber = None
            self._stop.wait(delay)
            delay = min(delay * 2, 15)

    def unsubscribe(self):
        if not self.is_started:
            return
        self._stop.set()
        ws = self._subscriber
        if ws is not None:
            ws.close()
        if self._thread is not threading.current_thread():
            self._thread.join(timeout=5)
        self.is_started = False

    def publish_message(self, message: str) -> None:
        raise RuntimeError(
            "Event subscriptions are receive-only. Use HTTP for requests."
        )
