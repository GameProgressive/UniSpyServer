
import threading
from redis.client import PubSub
from typing import Callable
from redis import Redis

from frontends.gamespy.library.abstractions.brocker import BrockerBase
from frontends.gamespy.library.configs import CONFIG



class RedisBrocker(BrockerBase):
    _client: Redis
    _subscriber: PubSub

    def subscribe(self):
        self._stop = threading.Event()
        self.is_started = True
        self._client = Redis.from_url(self.url, socket_timeout=5)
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
            except Exception as exc:
                if self.is_started:
                    self._logger.warn(f"Redis listener: {type(exc).__name__}")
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
