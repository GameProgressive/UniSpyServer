"""Loopback NATNEG adapter. Never fall back to an unencrypted peer."""

import argparse
import asyncio
import ipaddress
import logging
import secrets
import socket
import ssl
from functools import partial

from aioquic.asyncio.client import connect
from aioquic.quic.events import ConnectionTerminated

from frontends.library.abstractions.client import ClientBase
from frontends.library.network.quic.connection import configuration, read_key
from frontends.library.network.quic.fragmentation import Reassembly
from frontends.library.network.relay.session import expire, open_client
from frontends.library.transport.local import LocalHandler, LocalSwitcher
from frontends.relay.path import HEAD, PREFIX, PeerPath
from frontends.relay.wire import (
    ALPN,
    AUTO,
    AVAILABLE,
    FRAGMENT,
    GAME,
    HELLO,
    MAGIC,
    MAX_PAYLOAD,
    NAT,
    PATH,
    READY,
    Tunnel,
    fragments,
    nat_role,
)


class GameHandler(LocalHandler):
    def execute(self, game, data):
        game.last = asyncio.get_running_loop().time()
        if game.adapter.tunnel:
            game.sequence = (game.sequence + 1) & 0xFFFFFFFF
            for kind, payload in fragments(game.sequence, data):
                if game.path and game.path.active():
                    game.adapter.tunnel.send_peer(game.path, kind, payload)
                else:
                    game.adapter.tunnel.send(kind, game.role, payload)


class NegotiationHandler(LocalHandler):
    def execute(self, game, data):
        game.last = asyncio.get_running_loop().time()
        game.adapter.tunnel.send(NAT, game.role, data)


class GameSwitcher(LocalSwitcher):
    def __init__(self, client, data, kind):
        super().__init__(client, data)
        self.kind = kind

    def _process_raw_request(self):
        assert isinstance(self._client, GameClient)
        handler = NegotiationHandler if self.kind == NAT else GameHandler
        self.run(handler, self._client.game, self._raw_request)


class GameClient(ClientBase):
    game: "Game"

    def receive(self, kind, data):
        GameSwitcher(self, data, kind).handle()


class Game(asyncio.DatagramProtocol):
    task: asyncio.Task
    path: PeerPath | None

    def __init__(self, adapter, role):
        self.adapter, self.role = adapter, role
        self.sources = {}
        self.clients = {}
        self.path = None
        self.next_offer = 0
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
        self.participant(addr).receive(GAME, data)

    def _send_to_game(self, data, addr):
        # The initial NAT packet can arrive before the gameplay port is bound.
        if self.transport is not None:
            self.transport.sendto(data, addr)

    def participant(self, addr):
        if addr not in self.clients:
            client = open_client(
                GameClient,
                "Player",
                addr,
                lambda data: self._send_to_game(data, addr),
            )
            client.game = self
            client.connection.ip_endpoint = (
                f"{self.role}/{client.connection.ip_endpoint}"
            )
            client.on_connected()
            self.clients[addr] = client
        return self.clients[addr]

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
                self.participant(target).connection.send(data)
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
        for client in self.clients.values():
            client.on_disconnected()
        self.clients.clear()
        self.task.cancel()
        if self.transport:
            self.transport.close()


class QueryHandler(LocalHandler):
    def execute(self, listener, data):
        if not (7 <= len(data) <= 70 and data[0] == 9 and data[-1] == 0):
            return
        now = asyncio.get_running_loop().time()
        listener.pending = {k: v for k, v in listener.pending.items() if v[1] > now}
        if len(listener.pending) >= 128:
            return
        role = (secrets.randbits(32), 0)
        listener.pending[role] = (self._client, now + 2)
        listener.adapter.tunnel.send(AVAILABLE, role, data)


class QuerySwitcher(LocalSwitcher):
    def _process_raw_request(self):
        assert isinstance(self._client, QueryClient)
        self.run(QueryHandler, self._client.listener, self._raw_request)


class QueryClient(ClientBase):
    listener: "Availability"

    def _create_switcher(self, buffer: bytes):
        return QuerySwitcher(self, buffer)


class Availability(asyncio.DatagramProtocol):
    def __init__(self, adapter):
        self.adapter = adapter
        self.pending = {}

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        if not self.adapter.tunnel or not ipaddress.ip_address(addr[0]).is_loopback:
            return
        client = open_client(
            QueryClient,
            "QueryReport",
            addr,
            lambda reply: self.transport.sendto(reply, addr),
        )
        client.listener = self
        client.on_received(data)

    def reply(self, role, payload):
        pending = self.pending.pop(role, None)
        if pending and pending[1] > asyncio.get_running_loop().time():
            pending[0].connection.send(payload)


class Adapter(asyncio.DatagramProtocol):
    tunnel: "Client | None" = None

    def __init__(self, host, auto=False):
        self.auto = auto
        self.qr = Availability(self)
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
            game.participant(addr).receive(NAT, data)


class Client(Tunnel):
    def __init__(self, *args, adapter, **kwargs):
        super().__init__(*args, **kwargs)
        self.adapter = adapter
        self.ready = asyncio.Event()

    def send_peer(self, path, kind, payload):
        if self._transport is None:
            return
        self._transport.sendto(path.packet(kind, payload), path.addr)

    def datagram_received(self, data, addr):
        if not isinstance(data, bytes):
            return
        if not data.startswith(PREFIX):
            return super().datagram_received(data, addr)
        if self.adapter.tunnel is self and self.adapter.auto and len(data) >= HEAD.size:
            _, cookie, index, _ = HEAD.unpack_from(data)
            game = self.adapter.games.get((cookie, 1 - index))
            if game and game.path:
                game.path.accept(data, addr, self._transport, game.deliver)

    async def check_paths(self):
        while self.established:
            now = asyncio.get_running_loop().time()
            for game in self.adapter.games.values():
                if game.next_offer <= now and now - game.last < 115:
                    self.send(AUTO, game.role, b"")
                    game.next_offer = now + (10 if game.path else 0.25)
                if game.path:
                    game.path.probe(self._transport)
            await asyncio.sleep(0.2)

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
        elif self.adapter.tunnel is self and kind == AVAILABLE:
            self.adapter.qr.reply(role, payload)
        elif self.adapter.tunnel is self and role in self.adapter.games:
            if kind == PATH and self.adapter.auto and len(payload) == 70:
                game = self.adapter.games[role]
                if not game.path or game.path.offer != payload:
                    game.path = PeerPath(role, payload)
                return
            self.adapter.games[role].deliver(kind, payload)


async def run(args, adapter):
    config = configuration(True, ALPN)
    config.verify_mode = ssl.CERT_REQUIRED
    if args.ca:
        config.load_verify_locations(args.ca)
    key = read_key(args.client_key)
    delay = 1
    while True:
        probes = None
        try:
            async with connect(
                args.server,
                args.port,
                configuration=config,
                create_protocol=partial(Client, adapter=adapter),
            ) as tunnel:
                if not isinstance(tunnel, Client):
                    raise TypeError("Expected a relay tunnel")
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
                if adapter.auto:
                    probes = asyncio.create_task(tunnel.check_paths())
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
            if probes:
                probes.cancel()
                await asyncio.gather(probes, return_exceptions=True)
            for game in adapter.games.values():
                game.path = None
                game.next_offer = 0
        await asyncio.sleep(delay)
        delay = min(15, 2 * delay)


async def main(args):
    if not ipaddress.IPv4Address(args.bind).is_loopback:
        raise ValueError("The game-facing socket must use IPv4 loopback")
    adapter = Adapter(args.bind, args.mode == "auto")
    transport, _ = await asyncio.get_running_loop().create_datagram_endpoint(
        lambda: adapter, local_addr=(args.bind, args.nat_port)
    )
    try:
        if args.qr_port:
            await asyncio.get_running_loop().create_datagram_endpoint(
                lambda: adapter.qr, local_addr=(args.bind, args.qr_port)
            )
        await asyncio.gather(expire(adapter.games), run(args, adapter))
    finally:
        transport.close()
        if hasattr(adapter.qr, "transport"):
            adapter.qr.transport.close()
        for game in adapter.games.values():
            game.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    parser = argparse.ArgumentParser()
    parser.add_argument("--server", required=True)
    parser.add_argument("--port", type=int, default=4433)
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--nat-port", type=int, default=27901)
    parser.add_argument("--mode", choices=["relay", "auto"], default="relay")
    parser.add_argument("--qr-port", type=int, default=0)
    parser.add_argument("--ca")
    parser.add_argument("--client-key", required=True)
    asyncio.run(main(parser.parse_args()))
