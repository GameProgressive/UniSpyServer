import asyncio

import frontends.gamespy.protocols.quic_relay.contracts.wire as wire
from frontends.library.network.relay.forwarder import UdpForwarder

from ..aggregates.enums import NatCommand


class Leg(UdpForwarder):
    def __init__(self, owner, role, peer):
        self.owner, self.role, self.peer = owner, role, peer
        self.last = asyncio.get_running_loop().time()
        super().__init__()
        self.ready = False
        self.pending_grant = False
        self.next_grant = 0.0
        self.certificate = b""
        self.consent = None

    def datagram_received(self, data, addr):
        if len(data) < 12 or not data.startswith(wire.MAGIC):
            return
        if int.from_bytes(data[8:12], "big") != self.role[0]:
            return
        if data[7] == NatCommand.CONNECT:
            if len(data) != 20 or data[19] != 0:
                return
            self.ready = True
            # No remote endpoint ever crosses the tunnel in CONNECT.
            data = data[:12] + bytes(6) + data[18:]
        if self.peer:
            self.peer.send(wire.NAT, self.role, data)
