"""UDP bindings for backend-selected NATNEG pairs on one listener."""

from dataclasses import dataclass, field
from selectors import EVENT_READ, DefaultSelector
from socket import AF_INET, SOCK_DGRAM, socket
from threading import Event, Lock, Thread
from time import monotonic
from uuid import uuid4

import core.contracts.relay_requests as fnt
from core.contracts.relay import CreateRelay
from core.listener import format_event
from frontends.library.network.relay.rate_limit import Budget
from frontends.library.network.udp_handler import FullDatagramServer, UdpHandler
from frontends.relay.leases import LeaseClient

Endpoint = tuple[str, int]


@dataclass
class Binding:
    cookie: int
    peers: tuple[Endpoint, Endpoint]
    sock: socket
    expires: float
    id: str
    budget: Budget | None = None
    refresh_at: float = 0
    active: bool = False
    seen: set[Endpoint] = field(default_factory=set)


class RelayPorts:
    """Reserve both endpoints atomically before either CONNECT is sent."""

    def __init__(self, server: FullDatagramServer, ports: range):
        self.server = server
        self.main = server.socket
        self.ports = ports
        self.lock = Lock()
        self.rooms: dict[int, Binding] = {}
        self.routes: dict[tuple[socket, Endpoint], Binding] = {}
        self.extra: set[socket] = set()
        self.retired: set[socket] = set()
        self.done = Event()
        self.worker = Thread(target=self._receive, name="natneg-ports")

        self.control = Lock()
        self.leases = LeaseClient()
        self.sessions: dict[str, Binding] = {}
        self.renewals = Thread(
            target=self.leases.maintain,
            args=(self.done, self.lock, self.sessions, self._drop),
            name="natneg-leases",
        )

    def reserve(self, cookie: int, peers: tuple[Endpoint, Endpoint]) -> int:
        # Serialize competing CONNECTs without blocking the UDP forwarding lock.
        with self.control:
            self.expire(monotonic())
            with self.lock:
                if self.done.is_set() or peers[0] == peers[1]:
                    raise OSError("Invalid NATNEG binding")
                room = self.rooms.get(cookie)
                if room:
                    if set(room.peers) != set(peers):
                        raise OSError("Conflicting NATNEG cookie")
                    return room.sock.getsockname()[1]
                if len(self.rooms) >= 4096:
                    raise OSError("NATNEG session limit")
                sock = self.main
                if any((sock, peer) in self.routes for peer in peers):
                    sock = self._bind()
            room = Binding(cookie, peers, sock, 0, uuid4().hex)
            try:
                request = CreateRelay(
                    kind="natneg",
                    label=f"natneg:{cookie & 0xFFFFFFFF:08x}",
                    participants=[f"{ip}:{port}" for ip, port in peers],
                    local_only=True,
                    max_participants=2,
                    ttl_secs=30,
                )
                start = monotonic()
                result = self.leases.send(
                    fnt.LeaseCommand(
                        action="open", sessions=[room.id], allocation=request
                    )
                )
                duration = result.durations.get(room.id)
                if (
                    not duration
                    or result.capacity != 2
                    or start + duration <= monotonic()
                ):
                    raise OSError("Backend refused NATNEG lease")
                room.budget = Budget(result.packets_per_second, result.bytes_per_second)
                self.leases.extend(room, start, duration)
                with self.lock:
                    if self.done.is_set():
                        raise OSError("Listener stopped")
                    if sock is not self.main:
                        self.extra.add(sock)
                    self.sessions[room.id] = room
                    self.rooms[cookie] = room
                    for peer in peers:
                        self.routes[sock, peer] = room
                    return sock.getsockname()[1]
            except Exception:
                if sock is not self.main:
                    sock.close()
                self.leases.release([room.id])
                raise

    def _bind(self) -> socket:
        host = self.main.getsockname()[0]
        for port in self.ports:
            sock = socket(AF_INET, SOCK_DGRAM)
            try:
                sock.bind((host, port))
                return sock
            except OSError:
                sock.close()
        raise OSError("No available NATNEG relay port")

    def deliver(
        self, sock: socket, sender: Endpoint, payload: bytes, cookie: int | None
    ):
        with self.lock:
            room = self.routes.get((sock, sender))
            now = monotonic()
            if not room or room.expires <= now:
                return
            if cookie is not None:
                if cookie != room.cookie:
                    return
                room.seen.add(sender)
            if len(room.seen) != 2:
                return
            if room.budget is None or not room.budget.admit(now, len(payload), 1):
                return
            a, b = room.peers
            target = b if sender == a else a
            sock.sendto(payload, target)
            self.server.unispy_param.logger.info(
                format_event("send", repr(payload), prefix=f"[{target[0]}:{target[1]}]")
            )
            room.active = True

    def _drop(self, room: Binding):
        del self.rooms[room.cookie]
        del self.sessions[room.id]
        for peer in room.peers:
            del self.routes[room.sock, peer]
        self.extra.discard(room.sock)
        if room.sock is not self.main:
            self.retired.add(room.sock)

    def expire(self, now: float):
        with self.lock:
            for room in list(self.rooms.values()):
                if room.expires <= now:
                    self._drop(room)

    def _receive(self):
        # Only this thread closes extra sockets, after unregistering them.
        active: set[socket] = set()
        with DefaultSelector() as selector:
            while not self.done.is_set():
                self.expire(monotonic())
                with self.lock:
                    current = self.extra.copy()
                    retired, self.retired = self.retired, set()
                for sock in active - current:
                    selector.unregister(sock)
                for sock in retired:
                    sock.close()
                for sock in current - active:
                    selector.register(sock, EVENT_READ, sock)
                active = current
                for key, _ in selector.select(0.05):
                    addr = ("", 0)
                    packet = b""
                    try:
                        packet, addr = key.data.recvfrom(65535)
                        UdpHandler((packet, key.data), addr, self.server)
                    except Exception:
                        self.server.handle_error((packet, key.data), addr)
            for sock in active:
                sock.close()

    def close(self):
        self.done.set()
        if self.worker.is_alive():
            self.worker.join()
        if self.renewals.is_alive():
            self.renewals.join()
        with self.control:
            with self.lock:
                ids = list(self.sessions)
                for sock in self.extra | self.retired:
                    sock.close()
                self.extra.clear()
                self.retired.clear()
                self.rooms.clear()
                self.routes.clear()
                self.sessions.clear()
            self.leases.release(ids)
            self.leases.http.close()
