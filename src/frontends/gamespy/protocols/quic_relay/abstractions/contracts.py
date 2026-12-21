from typing import NamedTuple

import frontends.gamespy.protocols.quic_relay.contracts.wire as wire


class Datagram(NamedTuple):
    kind: int
    role: wire.Role
    payload: bytes
