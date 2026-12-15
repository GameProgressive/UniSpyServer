"""Encrypted relay. The only UDP control destination is the local NATNEG service."""

import argparse
import asyncio
import secrets
import socket
from contextlib import asynccontextmanager
from functools import partial

from aioquic.asyncio import serve
from aioquic.quic.events import ConnectionTerminated

from core.relay.wire import (
    AUTO,
    AVAILABLE,
    PATH,
    FRAGMENT,
    GAME,
    HELLO,
    MAGIC,
    NAT,
    READY,
    Tunnel,
    configuration,
    expire,
    nat_role,
    read_key,
)


class Leg(asyncio.DatagramProtocol):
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


class Server(Tunnel):
    epoch = secrets.token_bytes(16)
    identity = None

    def __init__(self, *args, keys, legs, port, allow_auto, qr_port, **kwargs):
        super().__init__(*args, **kwargs)
        self.keys, self.legs, self.port = keys, legs, port
        self.allow_auto, self.qr_port = allow_auto, qr_port
        self.generation = secrets.token_bytes(16)
        self.queries = set()

    def quic_event_received(self, event):
        super().quic_event_received(event)
        if isinstance(event, ConnectionTerminated):
            self.established = False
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
                sock.connect(("127.0.0.1", self.qr_port))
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
            self.identity = payload
            for leg in self.legs.values():
                if leg.owner == payload:
                    leg.peer = self
            self.send(READY, (0, 0), self.epoch)
            return
        if self.identity is None:
            return
        if kind == AVAILABLE:
            if (
                len(self.queries) < 32
                and 7 <= len(payload) <= 70
                and payload[0] == 9
                and payload[-1] == 0
            ):
                task = asyncio.create_task(self.available(role, payload))
                self.queries.add(task)
                task.add_done_callback(self.queries.discard)
            return
        leg = self.legs.get(role)
        other = self.legs.get((role[0], 1 - role[1]))
        loop = asyncio.get_running_loop()
        if kind == NAT:
            if nat_role(payload) != role:
                return
            if leg is None:
                if payload[7] != 0 or len(self.legs) >= 4096:
                    return
                if other and other.owner == self.identity:
                    return
                leg = self.legs[role] = Leg(self.identity, role, self)
                leg.task = loop.create_task(
                    loop.create_datagram_endpoint(
                        lambda: leg, remote_addr=("127.0.0.1", self.port)
                    )
                )
        if not leg or leg.peer is not self:
            return
        leg.last = loop.time()
        if kind == AUTO and self.allow_auto:
            leg.consent = self.generation
            self.offer_path(role, leg, other)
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
