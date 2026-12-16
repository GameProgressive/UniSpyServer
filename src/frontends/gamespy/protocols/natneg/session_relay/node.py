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
from .leases import LeaseClient
import core.contracts.relay_requests as fnt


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
        self.active = False
        self.refresh_at = 0.0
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
        self.control = threading.Lock()
        self.leases = LeaseClient(config)
        self.renewals = threading.Thread(target=self._renew, name="relay-leases")

    def _extend(self, session: Session, start: float, duration: int):
        session.expires = start + duration
        session.refresh_at = start + min(10, duration / 3)
        session.active = False

    def _renew(self):
        while not self.stop.wait(0.15):
            with self.lock:
                now = monotonic()
                ids = [
                    s.id
                    for s in self.sessions.values()
                    if s.active and s.refresh_at <= now < s.expires
                ]
            for offset in range(0, len(ids), 128):
                if self.stop.is_set():
                    return
                batch = ids[offset : offset + 128]
                start = monotonic()
                try:
                    result = self.leases.send(
                        fnt.LeaseCommand(action="renew", sessions=batch)
                    )
                except OSError:
                    break
                with self.lock:
                    for sid in batch:
                        session = self.sessions.get(sid)
                        if not session or session.refresh_at > start:
                            continue
                        duration = result.durations.get(sid)
                        if duration and session.expires > monotonic():
                            self._extend(session, start, duration)
                        else:
                            self._drop(session)

    def _release(self, ids: list[str]):
        for offset in range(0, len(ids), 128):
            try:
                self.leases.send(
                    fnt.LeaseCommand(
                        action="close", sessions=ids[offset : offset + 128]
                    )
                )
            except OSError:
                break  # Backend TTL also reclaims abandoned leases.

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
        # Serialize control operations, but never hold the UDP lock over HTTP.
        with self.control:
            with self.lock:
                self._expire()
                old = None
                if request.reuse_label:
                    old = next(
                        (
                            s
                            for s in self.sessions.values()
                            if s.kind == request.kind and s.label == request.label
                        ),
                        None,
                    )
                if old:
                    if old.limit != limit or old.initial != initial:
                        raise ValueError("Conflicting relay reservation")
                elif self.stop.is_set() or len(self.sessions) >= self.max_sessions:
                    raise OSError("Relay unavailable")
            if old:
                return self._change(old, None)
            session = Session(request, initial, limit, request.ttl_secs or self.ttl)
            session.sock = self._bind()
            try:
                start = monotonic()
                result = self.leases.send(
                    fnt.LeaseCommand(
                        action="open",
                        sessions=[session.id],
                        allocation=request.model_copy(
                            update={
                                "max_participants": limit,
                                "ttl_secs": int(session.ttl),
                            }
                        ),
                    )
                )
                duration = result.durations.get(session.id)
                if (
                    not duration
                    or result.capacity != limit
                    or start + duration <= monotonic()
                ):
                    raise ValueError("Relay reservation rejected")
                self._extend(session, start, duration)
                with self.lock:
                    self.selector.register(session.sock, EVENT_READ, session)
                    self.sessions[session.id] = session
                    return self._record(session)
            except Exception:
                session.sock.close()
                self._release([session.id])
                raise

    def _change(self, s: Session, add: str | None):
        member = address(add) if add is not None else None
        start = monotonic()
        result = self.leases.send(
            fnt.LeaseCommand(
                action="join" if member else "renew", sessions=[s.id], participant=add
            )
        )
        duration = result.durations.get(s.id)
        if not duration:
            raise ValueError("Relay membership or renewal rejected")
        with self.lock:
            self._expire()
            if s.id not in self.sessions or start + duration <= monotonic():
                raise KeyError(s.id)
            if member:
                s.pending.discard(member)
                s.confirmed.add(member)
                self._participant(s, member)
            if start + duration > s.expires:
                self._extend(s, start, duration)
            return self._record(s)

    def update(self, key: str, *, remove=False, add: str | None = None):
        with self.control:
            with self.lock:
                self._expire()
                s = self.sessions[key]
                if remove:
                    self._drop(s)
                elif add is None:
                    return self._record(s)
            if remove:
                self._release([s.id])
                return None
            return self._change(s, add)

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
        self.renewals.start()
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
                    session.active = True
                    client.on_received(packet)
            if monotonic() >= cleanup:
                with self.lock:
                    self._expire()
                cleanup = monotonic() + 1

    def close(self):
        self.stop.set()
        if self.thread.is_alive():
            self.thread.join()
        if self.renewals.is_alive():
            self.renewals.join()
        with self.control:
            with self.lock:
                ids = list(self.sessions)
                for session in list(self.sessions.values()):
                    self._drop(session)
                self.selector.close()
            self._release(ids)
            self.leases.http.close()
