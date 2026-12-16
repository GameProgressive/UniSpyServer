"""Encrypted relay. Only configured frontend listeners receive control traffic."""

import argparse
import asyncio
import os
import secrets
import socket
from contextlib import asynccontextmanager
from functools import partial

from aioquic.asyncio.server import serve
from aioquic.quic.events import ConnectionTerminated

from core.relay.settings import Relay, load
from core.relay.wire import (
    AUTO,
    AVAILABLE,
    FRAGMENT,
    GAME,
    HELLO,
    MAGIC,
    NAT,
    PATH,
    READY,
    Tunnel,
    configuration,
    expire,
    nat_role,
    read_key,
)
from frontends.library.abstractions.client import ClientBase
from frontends.library.transport.local import LocalHandler, LocalSwitcher
from frontends.relay.sessions import TunnelConnection, open_client


class Leg(asyncio.DatagramProtocol):
    task: asyncio.Task

    def __init__(self, owner, role, peer):
        self.owner, self.role, self.peer = owner, role, peer
        self.last = asyncio.get_running_loop().time()
        self.transport = None
        self.pending = []
        self.ready = False
        self.offer = None
        self.consent = None

    def control(self, data):
        if self.transport:
            self.transport.sendto(data)
        elif len(self.pending) < 8:
            self.pending.append(data)

    def connection_made(self, transport):
        self.transport = transport
        for data in self.pending:
            transport.sendto(data)
        self.pending.clear()

    def datagram_received(self, data, addr):
        if len(data) < 12 or not data.startswith(MAGIC):
            return
        if int.from_bytes(data[8:12], "big") != self.role[0]:
            return
        if data[7] == 5:
            if len(data) != 20 or data[19] != 0:
                return
            self.ready = True
            # No remote endpoint ever crosses the tunnel in CONNECT.
            data = data[:12] + bytes(6) + data[18:]
        if self.peer:
            self.peer.send(NAT, self.role, data)

    def close(self):
        self.task.cancel()
        if self.transport:
            self.transport.close()


class HelloHandler(LocalHandler):
    def execute(self, server, identity):
        server.identity = identity
        for leg in server.legs.values():
            if leg.owner == identity:
                leg.peer = server
        self._client.connection.send((READY, (0, 0), server.epoch))


class AvailabilityHandler(LocalHandler):
    def execute(self, server, role, payload):
        if (
            len(server.queries) < 32
            and 7 <= len(payload) <= 70
            and payload[0] == 9
            and payload[-1] == 0
        ):
            task = asyncio.create_task(server.available(role, payload))
            server.queries.add(task)
            task.add_done_callback(server.queries.discard)
        return


class RouteHandler(LocalHandler):
    def execute(self, server, kind, role, payload):
        leg = server.legs.get(role)
        other = server.legs.get((role[0], 1 - role[1]))
        loop = asyncio.get_running_loop()
        if kind == NAT:
            if nat_role(payload) != role:
                return
            if leg is None:
                if payload[7] != 0 or len(server.legs) >= 4096:
                    return
                if other and other.owner == server.identity:
                    return
                leg = server.legs[role] = Leg(server.identity, role, server)
                leg.task = loop.create_task(
                    loop.create_datagram_endpoint(
                        lambda: leg, remote_addr=(server.nat_host, server.port)
                    )
                )
        if not leg or leg.peer is not server:
            return
        leg.last = loop.time()
        if kind == AUTO and server.allow_auto:
            leg.consent = server.generation
            server.offer_path(role, leg, other)
        elif kind == NAT:
            leg.control(payload)
        elif (
            kind in (GAME, FRAGMENT)
            and leg.ready
            and other
            and other.ready
            and other.peer
        ):
            other.last = leg.last
            other.peer.send(kind, other.role, payload)


class RelaySwitcher(LocalSwitcher):
    def __init__(self, client, kind, role, payload):
        super().__init__(client, payload)
        self.kind = kind
        self.role = role

    def _process_raw_request(self):
        assert isinstance(self._client, RelayClient)
        server = self._client.server
        if self.kind == HELLO:
            self.run(HelloHandler, server, self._raw_request)
        elif self.kind == AVAILABLE:
            self.run(AvailabilityHandler, server, self.role, self._raw_request)
        elif self.kind in (NAT, AUTO, GAME, FRAGMENT):
            self.run(RouteHandler, server, self.kind, self.role, self._raw_request)


class RelayClient(ClientBase):
    server: "Server"

    def receive(self, kind, role, payload):
        RelaySwitcher(self, kind, role, payload).handle()


class Server(Tunnel):
    epoch = secrets.token_bytes(16)
    identity = None

    def __init__(
        self, *args, keys, legs, port, allow_auto, qr_port, nat_host, qr_host, **kwargs
    ):
        super().__init__(*args, **kwargs)
        self.keys, self.legs, self.port = keys, legs, port
        self.allow_auto, self.qr_port = allow_auto, qr_port
        self.generation = secrets.token_bytes(16)
        self.nat_host, self.qr_host = nat_host, qr_host
        self.queries = set()
        self.client = None

    def quic_event_received(self, event):
        super().quic_event_received(event)
        if isinstance(event, ConnectionTerminated):
            self.established = False
            if self.client is not None:
                self.client.on_disconnected()
                self.client = None
            for task in self.queries:
                task.cancel()
            for leg in self.legs.values():
                if leg.peer is self:
                    leg.peer = None

    async def available(self, role, payload):
        loop = asyncio.get_running_loop()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.setblocking(False)
            try:
                await loop.sock_connect(sock, (self.qr_host, self.qr_port))
                await loop.sock_sendall(sock, payload)
                reply = await asyncio.wait_for(loop.sock_recv(sock, 64), 1)
                if reply.startswith(bytes.fromhex("fefd09")):
                    self.send(AVAILABLE, role, reply)
            except (OSError, TimeoutError):
                return

    def offer_path(self, role, leg, other):
        # Only use the validated address observed by QUIC, never an address
        # supplied in a game message. A relay-only client is never advertised.
        if not (
            leg.consent == self.generation
            and other
            and other.peer
            and other.consent == other.peer.generation
            and leg.ready
            and other.ready
        ):
            return
        remote = other.peer
        endpoints = []
        for peer in (self, remote):
            path = peer._quic._network_paths[0]
            if not path.is_validated or ":" in path.addr[0]:
                return
            endpoints.append(
                socket.inet_aton(path.addr[0]) + path.addr[1].to_bytes(2, "big")
            )
        pair = (self.generation, remote.generation, *endpoints)
        if not leg.offer or not other.offer or leg.offer[0] != pair:
            a, b = secrets.token_bytes(32), secrets.token_bytes(32)
            leg.offer = pair, endpoints[1] + a + b
            other.offer = (
                (remote.generation, self.generation, *reversed(endpoints)),
                endpoints[0] + b + a,
            )
        self.send(PATH, role, leg.offer[1])
        remote.send(PATH, other.role, other.offer[1])

    def receive(self, kind, role, payload):
        if kind == HELLO:
            if payload not in self.keys or self.identity not in (None, payload):
                self.close(error_code=1)
                return
            if self.client is None:
                remote = self._quic._network_paths[0].addr
                self.client = open_client(
                    RelayClient,
                    "Relay",
                    remote,
                    self.send,
                    connection_type=TunnelConnection,
                )
                self.client.server = self
                self.client.on_connected()
        elif self.identity is None:
            return
        if self.client is not None:
            self.client.receive(kind, role, payload)


@asynccontextmanager
async def running(args):
    config = configuration(False)
    config.load_cert_chain(args.cert, args.key)
    legs = {}
    factory = partial(
        Server,
        legs=legs,
        keys={read_key(p) for p in args.clients},
        port=args.nat_port,
        allow_auto=args.mode == "auto",
        qr_port=args.qr_port,
        nat_host=os.getenv("UNISPY_RELAY_NAT_HOST", "127.0.0.1"),
        qr_host=os.getenv("UNISPY_RELAY_QR_HOST", "127.0.0.1"),
    )
    server = await serve(
        args.bind, args.port, configuration=config, create_protocol=factory, retry=True
    )
    cleaner = asyncio.create_task(expire(legs))
    try:
        yield
    finally:
        cleaner.cancel()
        await asyncio.gather(cleaner, return_exceptions=True)
        server.close()
        for leg in legs.values():
            leg.close()


async def main(args):
    async with running(args):
        await asyncio.Event().wait()


if __name__ == "__main__":
    if "UNISPY_RELAY_CONFIG" in os.environ:
        settings = load(Relay)
        if settings.mode == "direct":
            raise SystemExit("The relay frontend requires relay or auto mode")
        asyncio.run(main(settings))
        raise SystemExit(0)
    parser = argparse.ArgumentParser()
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=4433)
    parser.add_argument("--nat-port", type=int, default=27901)
    parser.add_argument("--qr-port", type=int, default=27900)
    parser.add_argument("--mode", choices=["relay", "auto"], default="relay")
    parser.add_argument("--cert", required=True)
    parser.add_argument("--key", required=True)
    parser.add_argument("--clients", nargs="+", required=True)
    asyncio.run(main(parser.parse_args()))
