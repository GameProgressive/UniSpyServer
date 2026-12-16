"""UDP bindings for backend-selected NATNEG pairs on one listener."""

from dataclasses import dataclass, field
from selectors import DefaultSelector, EVENT_READ
from socket import AF_INET, SOCK_DGRAM, socket
from threading import Event, Lock, Thread
from time import monotonic

from frontends.library.network.udp_handler import FullDatagramServer, UdpHandler

Endpoint = tuple[str, int]


@dataclass
class Binding:
    cookie: int
    peers: tuple[Endpoint, Endpoint]
    sock: socket
    expires: float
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

    def reserve(self, cookie: int, peers: tuple[Endpoint, Endpoint]) -> int:
        with self.lock:
            now = monotonic()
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
                self.extra.add(sock)
            room = Binding(cookie, peers, sock, now + 30)
            self.rooms[cookie] = room
            for peer in peers:
                self.routes[sock, peer] = room
            return sock.getsockname()[1]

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
            a, b = room.peers
            sock.sendto(payload, b if sender == a else a)
            room.expires = now + 30

    def expire(self, now: float):
        with self.lock:
            for key, room in list(self.rooms.items()):
                if room.expires > now:
                    continue
                del self.rooms[key]
                for peer in room.peers:
                    del self.routes[room.sock, peer]
                self.extra.discard(room.sock)
                if room.sock is not self.main:
                    self.retired.add(room.sock)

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
        with self.lock:
            for sock in self.extra | self.retired:
                sock.close()
            self.extra.clear()
            self.retired.clear()
            self.rooms.clear()
            self.routes.clear()
