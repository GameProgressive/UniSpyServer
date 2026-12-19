"""Authenticated opaque datagrams, bounded fanout and shared backend leases."""

import asyncio
from contextlib import asynccontextmanager
from functools import partial
from time import monotonic
from uuid import uuid4

from core.contracts.relay import CreateRelay
from core.contracts.relay_requests import LeaseCommand
from frontends.library.network.quic.connection import read_key
from frontends.library.network.relay.rate_limit import Budget
from frontends.library.network.relay.routing import fanout, recipients
from frontends.relay.leases import LeaseClient

from . import wire
from .transport import listen
from .tunnel import Tunnel


class RoomState:
    def __init__(self, spec):
        self.id = uuid4().hex
        self.allocation = CreateRelay(
            protocol=spec.protocol,
            kind="room",
            label=spec.label,
            max_participants=len(spec.clients),
        )
        self.members = {}
        self.expires = self.refresh_at = 0.0
        self.budget = Budget(0, 0)

    async def refresh(self, leases):
        opening = not self.expires
        command = LeaseCommand(
            action="open" if opening else "renew",
            sessions=[self.id],
            allocation=self.allocation if opening else None,
        )
        start = monotonic()
        result = await asyncio.to_thread(leases.send, command)
        duration = result.durations.get(self.id)
        if not duration or start + duration <= monotonic():
            raise RuntimeError("Relay lease rejected or expired")
        if opening:
            if result.capacity != self.allocation.max_participants:
                raise RuntimeError("Insufficient room capacity")
            self.budget = Budget(result.packets_per_second, result.bytes_per_second)
        self.expires = start + duration
        self.refresh_at = start + min(10, duration / 3)


class ServerTunnel(Tunnel):
    room: RoomState | None = None
    seat: int | None = None

    def __init__(self, *args, seats, **kwargs):
        super().__init__(*args, **kwargs)
        self.seats = seats

    def control(self, kind, payload):
        entry = self.seats.get(payload)
        if kind != wire.HELLO or entry is None:
            self.close(error_code=1)
            return
        room, seat = entry
        if (
            self.room is not None and (self.room, self.seat) != entry
        ) or monotonic() >= room.expires:
            self.close(error_code=1)
            return
        previous = room.members.get(seat)
        if previous is not None and previous is not self:
            previous.detach()
            previous.close()
        self.room, self.seat = entry
        room.members[seat] = self
        self.send_frame(bytes([wire.READY]))

    def authorized(self):
        return (
            self.room is not None
            and self.room.members.get(self.seat) is self
            and monotonic() < self.room.expires
        )

    def deliver(self, payload):
        room = self.room
        if room is None:
            return
        peers = recipients(room.members, self.seat)
        if room.budget.admit(monotonic(), len(payload), max(1, len(peers))):
            fanout(peers, lambda peer: peer.send_packet(payload))

    def detach(self):
        if self.room is not None and self.room.members.get(self.seat) is self:
            del self.room.members[self.seat]
        self.room = None


def provision(settings):
    rooms, seats = [], {}
    for spec in settings.rooms:
        room = RoomState(spec)
        rooms.append(room)
        for seat, path in enumerate(spec.clients):
            key = read_key(path)
            if key in seats:
                raise ValueError("Each relay seat needs a distinct key")
            seats[key] = room, seat
    return rooms, seats


@asynccontextmanager
async def running(settings, leases: LeaseClient):
    rooms, seats = provision(settings)
    try:
        for room in rooms:
            await room.refresh(leases)
        async with listen(
            settings, wire.ALPN, partial(ServerTunnel, seats=seats)
        ) as server:
            yield server, rooms
    finally:
        await asyncio.to_thread(leases.release, [room.id for room in rooms])
