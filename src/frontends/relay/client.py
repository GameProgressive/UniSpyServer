"""Loopback NATNEG adapter. Never fall back to an unencrypted peer."""

import argparse
import asyncio
import ipaddress
import logging
import secrets
import socket
import ssl
from functools import partial

from aioquic.asyncio import connect
from aioquic.quic.events import ConnectionTerminated

from core.relay.wire import (
    FRAGMENT,
    GAME,
    HELLO,
    MAGIC,
    MAX_PAYLOAD,
    NAT,
    READY,
    Reassembly,
    Tunnel,
    configuration,
    expire,
    fragments,
    nat_role,
    read_key,
)


class Game(asyncio.DatagramProtocol):
    def __init__(self, adapter, role):
        self.adapter, self.role = adapter, role
        self.sources = {}
        self.inits = {}
        self.sequence = secrets.randbits(32)
        self.assembly = Reassembly()
        self.last = asyncio.get_running_loop().time()
        self.transport = None

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        if addr != self.sources.get(0, self.sources.get(1)):
            return
        self.last = asyncio.get_running_loop().time()
        if self.adapter.tunnel:
            self.sequence = (self.sequence + 1) & 0xFFFFFFFF
            for kind, payload in fragments(self.sequence, data):
                self.adapter.tunnel.send(kind, self.role, payload)

    def deliver(self, kind, data):
        if not self.transport:
            return
        self.last = asyncio.get_running_loop().time()
        if kind == FRAGMENT:
            data = self.assembly.add(data)
            if data is None:
                return
            kind = GAME
        if kind == GAME:
            target = self.sources.get(0, self.sources.get(1))
            if target:
                self.transport.sendto(data, target)
        elif kind == NAT and len(data) >= 13 and data.startswith(MAGIC):
            if int.from_bytes(data[8:12], "big") != self.role[0]:
                return
            target = self.sources.get(1)
            if data[7] == 1:
                target = self.sources.get(data[12])
            elif data[7] == 5:
                if len(data) != 20:
                    return
                host, port = self.transport.get_extra_info("sockname")
                data = (
                    data[:12]
                    + socket.inet_aton(host)
                    + port.to_bytes(2, "big")
                    + data[18:]
                )
            elif data[7] != 14:
                return
            if target:
                self.adapter.transport.sendto(data, target)

    def close(self):
        self.task.cancel()
        if self.transport:
            self.transport.close()


class Adapter(asyncio.DatagramProtocol):
    tunnel = None

    def __init__(self, host):
        self.host = host
        self.games = {}
        self.epoch = None

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        if (
            not self.tunnel
            or len(data) > MAX_PAYLOAD
            or not ipaddress.ip_address(addr[0]).is_loopback
        ):
            return
        role = nat_role(data)
        if role is None:
            return
        loop = asyncio.get_running_loop()
        game = self.games.get(role)
        if data[7] == 0:
            if game is None:
                if len(self.games) >= 128:
                    return
                game = self.games[role] = Game(self, role)
                game.task = loop.create_task(
                    loop.create_datagram_endpoint(
                        lambda: game, local_addr=(self.host, 0)
                    )
                )
            if game.sources.get(data[12], addr) != addr:
                return
            game.sources[data[12]] = addr
            game.inits[data[12]] = data
        if game and addr in game.sources.values():
            game.last = loop.time()
            self.tunnel.send(NAT, role, data)


class Client(Tunnel):
    def __init__(self, *args, adapter, **kwargs):
        super().__init__(*args, **kwargs)
        self.adapter = adapter
        self.ready = asyncio.Event()

    def quic_event_received(self, event):
        super().quic_event_received(event)
        if isinstance(event, ConnectionTerminated):
            self.established = False
            if self.adapter.tunnel is self:
                self.adapter.tunnel = None

    def receive(self, kind, role, payload):
        if kind == READY:
            if self.adapter.epoch and self.adapter.epoch != payload:
                for game in self.adapter.games.values():
                    for init in game.inits.values():
                        self.send(NAT, game.role, init)
            self.adapter.epoch = payload
            self.adapter.tunnel = self
            self.ready.set()
        elif self.adapter.tunnel is self and role in self.adapter.games:
            self.adapter.games[role].deliver(kind, payload)


async def run(args, adapter):
    config = configuration(True)
    config.verify_mode = ssl.CERT_REQUIRED
    if args.ca:
        config.load_verify_locations(args.ca)
    key = read_key(args.client_key)
    delay = 1
    while True:
        try:
            async with connect(
                args.server,
                args.port,
                configuration=config,
                create_protocol=partial(Client, adapter=adapter),
            ) as tunnel:
                for _ in range(5):
                    tunnel.send(HELLO, (0, 0), key)
                    try:
                        await asyncio.wait_for(tunnel.ready.wait(), 1)
                        break
                    except TimeoutError:
                        continue
                else:
                    raise ConnectionError("Relay did not accept registration")
                delay = 1
                logging.info("QUIC relay ready")
                while tunnel.established:
                    await asyncio.sleep(5)
                    # aioquic shields its ping future. Close before awaiting
                    # a timed-out ping to consume the connection error.
                    ping = asyncio.create_task(tunnel.ping())
                    done, _ = await asyncio.wait({ping}, timeout=5)
                    if not done:
                        tunnel.close()
                    await ping
        except (ConnectionError, OSError, TimeoutError) as exc:
            logging.warning("Relay unavailable (%s)", type(exc).__name__)
        finally:
            adapter.tunnel = None
        await asyncio.sleep(delay)
        delay = min(15, 2 * delay)


async def main(args):
    if not ipaddress.IPv4Address(args.bind).is_loopback:
        raise ValueError("The game-facing socket must use IPv4 loopback")
    adapter = Adapter(args.bind)
    transport, _ = await asyncio.get_running_loop().create_datagram_endpoint(
        lambda: adapter, local_addr=(args.bind, args.nat_port)
    )
    try:
        await asyncio.gather(expire(adapter.games), run(args, adapter))
    finally:
        transport.close()
        for game in adapter.games.values():
            game.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser()
    parser.add_argument("--server", required=True)
    parser.add_argument("--port", type=int, default=4433)
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--nat-port", type=int, default=27901)
    parser.add_argument("--ca")
    parser.add_argument("--client-key", required=True)
    asyncio.run(main(parser.parse_args()))
