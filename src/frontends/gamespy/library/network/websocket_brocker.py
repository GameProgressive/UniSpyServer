import threading
from uuid import UUID

from pydantic import BaseModel
from websockets.exceptions import WebSocketException
from websockets.sync.client import ClientConnection, connect

from frontends.gamespy.library.abstractions.brocker import BrockerBase
from frontends.gamespy.library.log.log_manager import GLOBAL_LOGGER


class WebsocketMessage(BaseModel):
    """
    The websocket message from backends
    """
    sender_server_id: UUID
    message: str


class WebSocketListener(BrockerBase):
    _subscriber: ClientConnection | None
    _publisher: ClientConnection | None

    def subscribe(self):
        self._stop = threading.Event()
        self._publisher = self._subscriber = None
        self._thread = threading.Thread(target=self._listen)
        self._thread.start()

    @property
    def ip_port(self) -> str:
        if self._subscriber is None:
            raise ValueError("websocket disconnected")
        name = self._subscriber.socket.getsockname()
        return f"{name[0]}:{name[1]}"

    def _listen(self):
        delay = 1
        while not self._stop.is_set():
            try:
                with connect(self.url, open_timeout=3, close_timeout=2) as ws:
                    self._publisher = self._subscriber = ws
                    delay = 1
                    while not self._stop.is_set():
                        try:
                            message = ws.recv(timeout=1)
                        except TimeoutError:
                            continue
                        try:
                            self.receive_message(message)
                        except Exception as exc:
                            self._logger.warn(f"Websocket callback failed: {type(exc).__name__}")
            except (OSError, WebSocketException, EOFError) as exc:
                if not self._stop.is_set():
                    self._logger.warn(f"Websocket disconnected: {type(exc).__name__}")
            finally:
                self._publisher = self._subscriber = None
            self._stop.wait(delay)
            delay = min(delay * 2, 15)

    def unsubscribe(self):
        self._stop.set()
        ws = self._subscriber
        if ws is not None:
            ws.close()
        if self._thread is not threading.current_thread():
            self._thread.join(timeout=5)

    def publish_message(self, message: str):
        super().publish_message(message)
        if self._publisher is None:
            raise ValueError("websocket connection is not established")
        self._publisher.send(message)


COUNT = 0


def call_back(str):
    global COUNT
    COUNT += 1
    print(COUNT)
    # print(f"{datetime.now()}:{str}")


if __name__ == "__main__":
    ws = WebSocketListener(
        name="test_channel",
        url="ws://127.0.0.1:8080/GameSpy/Chat/ws",
        logger=GLOBAL_LOGGER,
        call_back_func=call_back,
    )
    ws.subscribe()

    msg = WebsocketMessage(
        sender_server_id=UUID("08ed7859-1d9e-448b-8fda-dabb845d85f9"),
        message="hello",
    )
    # while True:
    while True:
        ws.publish_message(msg.model_dump_json())
        pass
