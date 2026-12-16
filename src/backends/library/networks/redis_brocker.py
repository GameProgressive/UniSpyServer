"""Legacy adapter. Install redis separately to use it outside the server."""

import threading
from importlib import import_module
from typing import Any

from core.broker import BrockerBase


class RedisBrocker(BrockerBase):
    _client: Any
    _subscriber: Any

    def subscribe(self):
        self._stop = threading.Event()
        self.is_started = True
        self._client = import_module("redis").Redis.from_url(self.url, socket_timeout=5)
        self._client.ping()
        self._subscriber = self._client.pubsub()
        self._subscriber.subscribe(self._name)
        self._thread = threading.Thread(target=self.get_message, daemon=True)
        self._thread.start()

    def get_message(self):
        while self.is_started:
            try:
                m = self._subscriber.get_message(timeout=0.25)
                if m and isinstance(m.get("data"), bytes):
                    self.receive_message(m["data"].decode("utf-8"))
            except Exception as exc:  # noqa: BLE001 - legacy listener boundary
                if self.is_started:
                    self._logger.original_logger.warning(
                        f"Redis listener: {type(exc).__name__}"
                    )
                    self._stop.wait(1)

    def unsubscribe(self):
        self.is_started = False
        self._stop.set()
        self._thread.join(timeout=2)
        self._subscriber.close()
        self._client.close()

    def publish_message(self, message: str):
        assert isinstance(message, str)
        self._client.publish(self._name, message)
