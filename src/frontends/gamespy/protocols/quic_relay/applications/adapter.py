import asyncio
import ipaddress
import secrets
import socket

import frontends.gamespy.protocols.quic_relay.contracts.wire as wire
from frontends.library.network.quic.fragmentation import MAX_PAYLOAD, Reassembly
from frontends.library.network.relay.participant import Participants
from frontends.library.network.relay.session import (
    open_client,
)

from ..aggregates.enums import NatCommand
from ..contracts.requests import nat_role
from .client import GameClient, QueryClient
from .path import PeerPath
from .player import PlayerTunnel


class Game(asyncio.DatagramProtocol):
    task: asyncio.Task
    path: PeerPath | None

    def __init__(self, adapter, role):
        self.adapter, self.role = adapter, role
        self.sources = {}
        self.members = Participants[tuple[str, int], GameClient](4)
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
        self.participant(addr).receive(wire.GAME, data)

    def _send_to_game(self, data, addr):
        # The initial NAT packet can arrive before the gameplay port is bound.
        if self.transport is not None:
            self.transport.sendto(data, addr)

    def participant(self, addr):
        if addr not in self.members.clients:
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
            self.members.attach(addr, client)
        return self.members.clients[addr]

    def deliver(self, kind, data):
        if not self.transport:
            return
        self.last = asyncio.get_running_loop().time()
        if kind == wire.FRAGMENT:
            data = self.assembly.add(data)
            if data is None:
                return
            kind = wire.GAME
        if kind == wire.GAME:
            target = self.sources.get(0, self.sources.get(1))
            if target:
                self.participant(target).connection.send(data)
        elif kind == wire.NAT and len(data) >= 13 and data.startswith(wire.MAGIC):
            if int.from_bytes(data[8:12], "big") != self.role[0]:
                return
            target = self.sources.get(1)
            if data[7] == NatCommand.INIT_ACK:
                target = self.sources.get(data[12])
            elif data[7] == NatCommand.CONNECT:
                if len(data) != 20:
                    return
                host, port = self.transport.get_extra_info("sockname")
                data = (
                    data[:12]
                    + socket.inet_aton(host)
                    + port.to_bytes(2, "big")
                    + data[18:]
                )
            elif data[7] != NatCommand.REPORT_ACK:
                return
            if target:
                self.adapter.transport.sendto(data, target)

    def close(self):
        self.members.disconnect_all()
        self.task.cancel()
        if self.transport:
            self.transport.close()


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
    tunnel: "PlayerTunnel | None" = None

    def disconnected(self):
        for game in self.games.values():
            game.path = None
            game.next_offer = 0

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
        if data[7] == NatCommand.INIT:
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
            game.participant(addr).receive(wire.NAT, data)
