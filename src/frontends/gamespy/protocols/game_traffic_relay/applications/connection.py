"""GameSpy cookie ownership, local to one UDP listener."""

from threading import RLock
from time import monotonic
from typing import TYPE_CHECKING

from frontends.library.network.relay.registry import Registry
from frontends.library.network.relay.routing import recipients
from frontends.library.network.relay.session import Session

if TYPE_CHECKING:
    from .client import Client


class ConnectionListener:
    def __init__(self):
        self.lock = RLock()
        self.sessions: Registry[int, Session[str, "Client"]] = Registry()
        self.endpoints: dict[str, "Client"] = {}

    def join(self, cookie: int, client: "Client") -> bool:
        key = client.connection.ip_endpoint
        if key in self.endpoints:
            return False
        room = self.sessions.get(cookie)
        if room is None:
            room = self.sessions[cookie] = Session(2, 30, monotonic())
        if len(room.clients) >= 2:
            return False
        room.attach(key, client)
        room.touch(monotonic())
        client.info.cookie = cookie
        self.endpoints[key] = client
        client.on_connected()
        return True

    def peer(self, client: "Client"):
        cookie = client.info.cookie
        if cookie is None:
            return None
        room = self.sessions.get(cookie)
        key = client.connection.ip_endpoint
        if room is None or room.clients.get(key) is not client:
            return None
        room.touch(monotonic())
        peers = recipients(room.clients, key)
        return peers[0] if peers else None

    def cleanup(self, *, close=False):
        with self.lock:
            due = (
                list(self.sessions.values())
                if close
                else self.sessions.due(monotonic())
            )
            for room in due:
                for key in room.clients:
                    del self.endpoints[key]
                room.disconnect_all()
            if due:
                for cookie in [k for k, v in self.sessions.items() if not v.clients]:
                    del self.sessions[cookie]
            return len(self.endpoints)
