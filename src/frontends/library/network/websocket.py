import json
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4
import threading

from websockets.exceptions import WebSocketException
from websockets.sync.client import connect
from websockets.sync.connection import Connection

from core.broker import BrockerBase
from core.contracts.websocket import WebsocketMessage as WebsocketMessage

from .frontend_token import grant


class WebSocketListener(BrockerBase):
    additional_headers: dict[str, str] | None = None
    _subscriber: object = None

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
        if not isinstance(subscriber, Connection):
            raise ValueError("websocket disconnected")
        name = subscriber.socket.getsockname()
        return f"{name[0]}:{name[1]}"

    def _listen(self):
        delivered = {}
        delay = 1
        while not self._stop.is_set():
            try:
                credentials = grant.credentials(self.url)
                with connect(
                    self.url,
                    open_timeout=3,
                    close_timeout=2,
                    additional_headers=self.additional_headers or None,
                    **(
                        {"ssl": grant.context, "proxy": None}
                        if self.url.startswith("wss://")
                        else {}
                    ),
                ) as ws:
                    server = parse_qs(urlsplit(self.url).query)["server_id"][0]
                    auth = dict(credentials)
                    if self.url.startswith("wss://") and grant.key is not None:
                        nonce = json.loads(ws.recv(timeout=5))["nonce"]
                        auth["dpop_proof"] = grant.proof(
                            self.url.replace("wss://", "https://", 1),
                            credentials["frontend_token"],
                            nonce=nonce,
                            method="GET",
                        )
                    ws.send(
                        json.dumps(
                            {
                                "event_ack": True,
                                "info": dict(
                                    auth,
                                    server_id=server,
                                    connection_id=str(uuid4()),
                                ),
                            }
                        )
                    )
                    self._subscriber = ws
                    delay = 1
                    while not self._stop.is_set():
                        if credentials != grant.credentials(self.url):
                            break
                        try:
                            message = ws.recv(timeout=1)
                        except TimeoutError:
                            continue
                        try:
                            if isinstance(message, str):
                                try:
                                    packet = json.loads(message)
                                except ValueError:
                                    packet = None
                                if isinstance(packet, dict) and set(packet) == {
                                    "event_id",
                                    "opaque_payload",
                                }:
                                    event = packet["event_id"]
                                    if event not in delivered:
                                        self.receive_message(packet["opaque_payload"])
                                        delivered[event] = True
                                        if len(delivered) > 4096:
                                            delivered.pop(next(iter(delivered)))
                                    ws.send(event)
                                else:
                                    self.receive_message(message)
                        except Exception as exc:
                            self._logger.warn(
                                f"Websocket callback failed: {type(exc).__name__}"
                            )
            except (
                OSError,
                WebSocketException,
                EOFError,
                ValueError,
                KeyError,
                TypeError,
            ) as exc:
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
        if isinstance(ws, Connection):
            ws.close()
        if self._thread is not threading.current_thread():
            self._thread.join(timeout=5)
        self.is_started = False

    def publish_message(self, message: str) -> None:
        raise RuntimeError(
            "Event subscriptions are receive-only. Use HTTP for requests."
        )
