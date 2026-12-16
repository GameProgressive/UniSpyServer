"""Pre-negotiation is local to the NATNEG listener, like ERT."""

from threading import Lock
from time import monotonic

from frontends.gamespy.protocols.natneg.abstractions.contracts import MAGIC_DATA
from frontends.gamespy.protocols.natneg.abstractions.handler import CmdHandlerBase
from frontends.gamespy.protocols.natneg.applications.client import Client
from frontends.library.network.relay.expiration import expired
from frontends.library.network.relay.routing import paired


class Pending:
    def __init__(self):
        self.lock = Lock()
        self.slots: dict[tuple[int, int], tuple[float, bytes, Client]] = {}
        self.leases: dict[bytes, tuple[int, float]] = {}
        self.sweep = 0.0

    def receive(
        self, packet: bytes, client: Client, now: float
    ) -> list[tuple[Client, bytes]]:
        if (
            len(packet) < 18
            or packet[:6] != MAGIC_DATA
            or packet[7] != 15
            or packet[12] > 1
        ):
            return []
        cookie = int.from_bytes(packet[8:12], "big")
        index = packet[12]
        with self.lock:
            if now >= self.sweep:
                for slot in expired(self.slots, now, lambda value: value[0]):
                    del self.slots[slot]
                for lease in expired(self.leases, now, lambda value: value[1]):
                    del self.leases[lease]
                self.sweep = now + 1
            key = (cookie, index)
            current, other = paired(self.slots, key, (cookie, 1 - index))
            if current and current[0] > now:
                if (
                    current[1][6] != packet[6]
                    or current[2].connection.remote_ip != client.connection.remote_ip
                ):
                    return []
            elif len(self.slots) >= 8192:
                return []
            self.slots[key] = (now + 30, packet[:18], client)
            replies = [(client, packet)]
            state = 0
            if other and other[0] > now:
                _, peer, remote = other
                ids = {packet[14:18], peer[14:18]}
                state = 1
                if (
                    len(ids) == 2
                    and len(self.leases.keys() | ids) <= 8192
                    and all(
                        i not in self.leases
                        or self.leases[i][0] == cookie
                        or self.leases[i][1] <= now
                        for i in ids
                    )
                ):
                    for i in ids:
                        if i not in self.leases or self.leases[i][1] <= now:
                            self.leases[i] = (cookie, now + 30)
                    state = 2
                    replies.append((remote, peer))
            return [
                (target, p[:7] + bytes([16]) + p[8:13] + bytes([state]) + p[14:18])
                for target, p in replies
            ]


pending = Pending()


class PreInitHandler(CmdHandlerBase):
    _client: Client

    def _data_operate(self) -> None:
        for client, ack in pending.receive(
            self._request.raw_request, self._client, monotonic()
        ):
            client.connection.send(ack)
