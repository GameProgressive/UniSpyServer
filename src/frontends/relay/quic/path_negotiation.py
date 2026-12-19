"""Offer a direct path only while both peers still own their observed endpoints."""

import asyncio
import hashlib
import socket

import core.contracts.relay_requests as fnt

from .policy import Policy


class PathNegotiation:
    generation: bytes
    queries: set
    policy: Policy | None
    legs: dict
    path_kind: int
    path_version: bytes

    def offer_path(self, role, leg, other):
        if not (
            leg.consent == self.generation
            and other
            and other.peer
            and other.consent == other.peer.generation
            and leg.ready
            and other.ready
        ):
            return
        left, right = (leg, other) if role[1] == 0 else (other, leg)
        if left.pending_grant or asyncio.get_running_loop().time() < left.next_grant:
            return
        peers = []
        endpoints = []
        for member in (left, right):
            peer = member.peer
            path = peer._quic._network_paths[0]
            if not path.is_validated or ":" in path.addr[0]:
                return
            ip, port = path.addr[:2]
            endpoints.append(socket.inet_aton(ip) + port.to_bytes(2, "big"))
            peers.append(
                fnt.Endpoint(
                    ip=ip,
                    port=port,
                    generation=peer.generation.hex(),
                    identity=hashlib.sha256(peer.identity).hexdigest(),
                    ready=member.ready,
                    consent=member.consent == peer.generation,
                )
            )
        cert = right.certificate
        if not cert or len(self.queries) >= 32:
            return
        left.pending_grant = True

        async def request():
            try:
                if self.policy is None:
                    return
                grant = await self.policy.authorize(role[0], tuple(peers), cert)
                for member, observed in zip((left, right), peers):
                    if (
                        self.legs.get(member.role) is not member
                        or not member.peer
                        or not member.peer._quic._network_paths[0].is_validated
                        or member.peer.generation.hex() != observed.generation
                        or member.peer._quic._network_paths[0].addr[:2]
                        != (str(observed.ip), observed.port)
                    ):
                        return
                if not grant or right.certificate != cert:
                    return
                left.peer.send(
                    self.path_kind,
                    left.role,
                    self.path_version + endpoints[1] + grant + cert,
                )
                right.peer.send(
                    self.path_kind, right.role, self.path_version + endpoints[0] + grant
                )
                left.next_grant = asyncio.get_running_loop().time() + 2
            finally:
                left.pending_grant = False

        left.next_grant = asyncio.get_running_loop().time() + 0.5
        task = asyncio.create_task(request())
        self.queries.add(task)
        task.add_done_callback(self.queries.discard)
