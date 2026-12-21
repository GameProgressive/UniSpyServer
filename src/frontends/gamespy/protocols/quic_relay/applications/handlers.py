import asyncio
import secrets

import frontends.gamespy.protocols.quic_relay.contracts.wire as wire
from frontends.library.transport.local import LocalHandler

from ..abstractions.handler import RouteHandler
from ..aggregates.enums import NatCommand
from ..contracts.requests import is_query, nat_role
from ..contracts.responses import fragments
from .leg import Leg


class HelloHandler(LocalHandler):
    def execute(self, server, identity):
        server.identity = identity
        for leg in server.legs.values():
            if leg.owner == identity:
                leg.peer = server
        self._client.connection.send((wire.READY, (0, 0), server.epoch))


class AvailabilityHandler(LocalHandler):
    def execute(self, server, role, payload):
        if len(server.queries) < 32 and is_query(payload):
            task = asyncio.create_task(server.available(role, payload))
            server.queries.add(task)
            task.add_done_callback(server.queries.discard)
        return


class NatHandler(RouteHandler):
    def resolve(self, server, role, payload, leg, other):
        if nat_role(payload) != role:
            return None
        if leg is None:
            if payload[7] != NatCommand.INIT or len(server.legs) >= 4096:
                return None
            if other and other.owner == server.identity:
                return None
            leg = server.legs[role] = Leg(server.identity, role, server)
            loop = asyncio.get_running_loop()
            leg.task = loop.create_task(
                loop.create_datagram_endpoint(
                    lambda: leg, remote_addr=(server.nat_host, server.port)
                )
            )
        return leg

    def route(self, server, kind, leg, other, payload):
        leg.control(payload)


class AutoHandler(RouteHandler):
    def route(self, server, kind, leg, other, payload):
        if server.allow_auto and payload.startswith(wire.PEER_VERSION):
            cert = payload[len(wire.PEER_VERSION) :]
            if (leg.role[1] == 0 and cert) or (
                leg.role[1] == 1 and not 128 <= len(cert) <= 900
            ):
                return
            leg.certificate = cert
            leg.consent = server.generation
            server.offer_path(leg.role, leg, other)


class ForwardHandler(RouteHandler):
    def route(self, server, kind, leg, other, payload):
        if leg.ready and other and other.ready and other.peer:
            other.last = leg.last
            other.peer.send(kind, other.role, payload)


class GameHandler(LocalHandler):
    def execute(self, game, data):
        game.last = asyncio.get_running_loop().time()
        if game.adapter.tunnel:
            game.sequence = (game.sequence + 1) & 0xFFFFFFFF
            for kind, payload in fragments(game.sequence, data):
                if not (
                    game.path
                    and game.path.active()
                    and game.adapter.tunnel.send_peer(game.path, kind, payload)
                ):
                    game.adapter.tunnel.send(kind, game.role, payload)


class NegotiationHandler(LocalHandler):
    def execute(self, game, data):
        game.last = asyncio.get_running_loop().time()
        game.adapter.tunnel.send(wire.NAT, game.role, data)


class QueryHandler(LocalHandler):
    def execute(self, listener, data):
        if not is_query(data):
            return
        now = asyncio.get_running_loop().time()
        listener.pending = {k: v for k, v in listener.pending.items() if v[1] > now}
        if len(listener.pending) >= 128:
            return
        role = (secrets.randbits(32), 0)
        listener.pending[role] = (self._client, now + 2)
        listener.adapter.tunnel.send(wire.AVAILABLE, role, data)
