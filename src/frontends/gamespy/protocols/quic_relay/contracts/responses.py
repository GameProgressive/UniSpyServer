from .layout import HEADER
import core.contracts.gamespy.quic_relay.wire as wire
from frontends.library.network.quic.fragmentation import fragments as split


def encode(kind: int, role: wire.Role, payload: bytes) -> bytes:
    return HEADER.pack(kind, *role) + payload


def fragments(sequence, payload):
    yield from split(sequence, payload, wire.GAME, wire.FRAGMENT)
