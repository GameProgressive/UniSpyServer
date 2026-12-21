import frontends.gamespy.protocols.quic_relay.contracts.wire as wire
from frontends.library.network.quic.fragmentation import MAX_PAYLOAD

from ..abstractions.contracts import Datagram
from .layout import HEADER


def parse(frame: bytes) -> Datagram | None:
    if HEADER.size <= len(frame) <= HEADER.size + MAX_PAYLOAD:
        kind, cookie, index = HEADER.unpack_from(frame)
        if index < 2:
            return Datagram(kind, (cookie, index), frame[HEADER.size :])
    return None


def is_query(data: bytes) -> bool:
    return 7 <= len(data) <= 70 and data[0] == 9 and data[-1] == 0


def nat_role(packet):
    if len(packet) < 14 or not packet.startswith(wire.MAGIC):
        return None
    kind = packet[7]
    if kind == 0 and (len(packet) < 21 or packet[12] > 3):
        return None
    if kind not in (0, 3, 6, 13):
        return None
    index = packet[13]
    if index in (0, 1):
        return int.from_bytes(packet[8:12], "big"), index
    return None
