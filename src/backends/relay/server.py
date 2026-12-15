"""Encrypted relay. The only UDP control destination is the local NATNEG service."""

import argparse
import asyncio
import secrets
from functools import partial

from aioquic.asyncio import serve
from aioquic.quic.events import ConnectionTerminated

from core.relay.wire import (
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

    def __init__(self, *args, keys, legs, port, **kwargs):
        super().__init__(*args, **kwargs)
        self.keys, self.legs, self.port = keys, legs, port

    def quic_event_received(self, event):
        super().quic_event_received(event)
        if isinstance(event, ConnectionTerminated):
            self.established = False
            for leg in self.legs.values():
                if leg.peer is self:
                    leg.peer = None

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
        if kind == NAT:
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


async def main(args):
    config = configuration(False)
    config.load_cert_chain(args.cert, args.key)
    legs = {}
    factory = partial(
        Server, legs=legs, keys={read_key(p) for p in args.clients}, port=args.nat_port
    )
    server = await serve(
        args.bind, args.port, configuration=config, create_protocol=factory, retry=True
    )
    try:
        await expire(legs)
    finally:
        server.close()
        for leg in legs.values():
            leg.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=4433)
    parser.add_argument("--nat-port", type=int, default=27901)
    parser.add_argument("--cert", required=True)
    parser.add_argument("--key", required=True)
    parser.add_argument("--clients", nargs="+", required=True)
    asyncio.run(main(parser.parse_args()))
