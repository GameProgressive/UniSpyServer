from typing import NamedTuple

import core.contracts.gamespy.quic_relay.wire as wire


class Datagram(NamedTuple):
    kind: int
    role: wire.Role
    payload: bytes
