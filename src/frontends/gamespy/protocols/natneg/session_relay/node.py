"""One bounded UDP reactor for all relay allocations, including idle expiry."""

from core.settings import runtime_options
import hashlib
import re
import socket
import threading
from contextlib import suppress
from selectors import EVENT_READ, DefaultSelector
from time import monotonic
from uuid import uuid4

from core.contracts.relay import Address, CreateRelay, address
from core.log_manager import GLOBAL_LOGGER
from frontends.library.abstractions.connections import ServerParams
from frontends.library.network.endpoint import EndpointConnection
from frontends.library.network.relay.rate_limit import Budget
from frontends.library.network.relay.registry import Registry
from frontends.library.network.relay.session import Session as RelaySession

from .applications.participant import Client


def _number(name: str, default: int, maximum: int = 2**40) -> int:
    n = int(runtime_options.get("UNISPY_URS_" + name, str(default)))
    if not 1 <= n <= maximum:
        raise ValueError(f"Invalid URS {name}")
    return n


def _budget(per_session=False):
    prefix = "SESSION_" if per_session else ""
    return Budget(
        _number(prefix + "PACKETS_PER_SEC", 10000 if per_session else 100000),
        _number(prefix + "BYTES_PER_SEC", (10 if per_session else 100) * 1024**2),
    )


def _format(addr: Address) -> str:
    return f"{addr[0]}:{addr[1]}"


class Session(RelaySession[Address, Client]):
    def __init__(
        self, request: CreateRelay, initial: set[Address], limit: int, ttl: int
    ):
        self.id = uuid4().hex
        self.kind = request.kind
        self.label = request.label
        self.initial = initial
        self.pending = initial.copy()
        super().__init__(limit, ttl, monotonic())
        self.confirmed: set[Address] = set()
        self.budget = _budget(True)
        self.cookie: bytes | None = None
        self.sock: socket.socket
        if self.kind == "natneg" and self.label and self.label.startswith("natneg:"):
            if not re.fullmatch("natneg:[0-9a-fA-F]{8}", self.label):
                raise ValueError("Invalid NATNEG label")
            self.cookie = bytes.fromhex(self.label[7:])

    def confirm(self, source: Address, packet: bytes) -> bool:
        if source in self.confirmed:
            return True
        pending = source
        if self.cookie is not None:
            if not (
                len(packet) == 20
                and packet.startswith(bytes.fromhex("fdfc1e666ab2"))
                and 1 <= packet[6] <= 4
                and packet[7] == 7
                and packet[8:12] == self.cookie
            ):
                return False
            if pending not in self.pending:
                candidates = [addr for addr in self.pending if addr[0] == source[0]]
                if len(candidates) != 1:
                    return False
                pending = candidates[0]
        if pending not in self.pending:
            return False
        self.pending.remove(pending)
        self.confirmed.add(source)
        return True


class Node:
    def __init__(self, config):
        self.params = ServerParams(config, Client, GLOBAL_LOGGER)
        self.start = _number("PORT_START", 31000, 65535)
        self.end = _number("PORT_END", 31999, 65535)
        if self.start > self.end:
            raise ValueError("Empty URS port range")
        self.current = self.start
        self.ip = runtime_options.get("UNISPY_URS_BIND_IP", "0.0.0.0")
        if self.ip != "0.0.0.0":
            address(self.ip + ":1")
        self.advertise = address(
            runtime_options.get("UNISPY_URS_ADVERTISE_IP", "127.0.0.1") + ":1"
        )[0]
        self.name = runtime_options.get("UNISPY_URS_NODE_ID", "node-0")
        self.region = runtime_options.get("UNISPY_URS_REGION", "default")
        self.max_sessions = _number("MAX_SESSIONS", 4096)
        self.limit = _number("MAX_PARTICIPANTS", 8, 64)
        self.size = _number("MAX_PACKET_SIZE", 2048, 65507)
        self.ttl = _number("SESSION_TTL_SECS", 120, 86400)
        self.budget = _budget()
        self.lock = threading.Lock()
        self.sessions: Registry[str, Session] = Registry()
        self.selector = DefaultSelector()
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.run, name="URS")

    def _bind(self) -> socket.socket:
        for _ in range(self.end - self.start + 1):
            port = self.current
            self.current = port + 1 if port < self.end else self.start
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                sock.setblocking(False)
                sock.bind((self.ip, port))
                return sock
            except OSError:
                sock.close()
        raise OSError("URS ports exhausted")

    def _drop(self, session: Session):
        del self.sessions[session.id]
        self.selector.unregister(session.sock)
        session.disconnect_all()
        session.sock.close()

    def _expire(self):
        now = monotonic()
        for session in self.sessions.due(now):
            self._drop(session)

    def _record(self, s: Session):
        members = sorted(s.pending | s.confirmed)
        return {
            "session_id": s.id,
            "kind": s.kind,
            "label": s.label,
            "node_id": self.name,
            "region": self.region,
            "relay_addr": f"{self.advertise}:{s.sock.getsockname()[1]}",
            "relay_key": max(
                1,
                int.from_bytes(
                    hashlib.md5(s.id.encode(), usedforsecurity=False).digest()[:4],
                    "big",
                ),
            ),
            "participant_count": len(members),
            "max_participants": s.limit,
            "participants": list(map(_format, members)),
            "initial_participants": list(map(_format, sorted(s.initial))),
            "expires_in_secs": max(0, int(s.expires - monotonic())),
        }

    def info(self):
        with self.lock:
            self._expire()
            count = len(self.sessions)
            return {
                "node_id": self.name,
                "region": self.region,
                "api_url": runtime_options.get("UNISPY_URS_API_URL"),
                "advertise_ip": self.advertise,
                "port_start": self.start,
                "port_end": self.end,
                "active_sessions": count,
                "available_ports": self.end - self.start + 1 - count,
                "max_sessions": self.max_sessions,
                "draining": self.stop.is_set(),
            }

    def allocate(self, request: CreateRelay):
        initial = {address(p) for p in request.participants}
        limit = request.max_participants or self.limit
        if request.kind == "natneg":
            if len(initial) != 2 or len(request.participants) != 2:
                raise ValueError("Expected a pair")
            limit = min(limit, 2)
        if (
            len(initial) > limit
            or limit > self.limit
            or (request.reuse_label and not request.label)
        ):
            raise ValueError("Invalid relay allocation")
        with self.lock:
            self._expire()
            if request.reuse_label:
                for old in self.sessions.values():
                    if old.kind == request.kind and old.label == request.label:
                        if old.limit != limit:
                            raise ValueError("Conflicting relay capacity")
                        if old.kind == "natneg" and old.initial != initial:
                            raise ValueError("Conflicting NATNEG membership")
                        old.touch(monotonic())
                        return self._record(old)
            if self.stop.is_set() or len(self.sessions) >= self.max_sessions:
                raise OSError("URS unavailable")
            session = Session(request, initial, limit, request.ttl_secs or self.ttl)
            session.sock = self._bind()
            try:
                self.selector.register(session.sock, EVENT_READ, session)
            except Exception:
                session.sock.close()
                raise
            self.sessions[session.id] = session
            return self._record(session)

    def update(self, key: str, *, remove=False, add: str | None = None):
        with self.lock:
            self._expire()
            s = self.sessions[key]
            if remove:
                self._drop(s)
                return None
            if add is not None:
                if s.kind == "natneg":
                    raise ValueError("Negotiated peers require a matching ping")
                member = address(add)
                if len(s.pending | s.confirmed | {member}) > s.limit:
                    raise ValueError("Participant limit reached")
                s.pending.discard(member)
                s.confirmed.add(member)
                self._participant(s, member)
                s.touch(monotonic())
            return self._record(s)

    def _participant(self, session: Session, source: Address) -> Client:
        client = session.clients.get(source)
        if client is None:
            connection = EndpointConnection(
                source,
                self.params,
                lambda data, sock=session.sock, addr=source: sock.sendto(data, addr),
            )
            client = connection._client
            assert isinstance(client, Client)
            client.join(session, source)
            session.attach(source, client)
        return client

    def run(self):
        cleanup = monotonic() + 1
        while not self.stop.is_set():
            for key, _ in self.selector.select(0.1):
                session: Session = key.data
                with self.lock, suppress(OSError):
                    if session.id not in self.sessions:
                        continue
                    packet, source = session.sock.recvfrom(self.size + 1)
                    now = monotonic()
                    if (
                        not packet
                        or len(packet) > self.size
                        or now >= session.expires
                        or not session.confirm(source, packet)
                    ):
                        continue
                    client = self._participant(session, source)
                    copies = max(1, len(session.confirmed) - 1)
                    if not session.budget.admit(
                        now, len(packet), copies
                    ) or not self.budget.admit(now, len(packet), copies):
                        continue
                    session.touch(now)
                    client.on_received(packet)
            if monotonic() >= cleanup:
                with self.lock:
                    self._expire()
                cleanup = monotonic() + 1

    def close(self):
        self.stop.set()
        if self.thread.is_alive():
            self.thread.join()
        with self.lock:
            for session in list(self.sessions.values()):
                self._drop(session)
            self.selector.close()
