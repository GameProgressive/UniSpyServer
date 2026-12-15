import os
import struct
from itertools import permutations

_ORDERS = tuple(permutations(range(4)))
_RECORD_SIZE = 220


def valid_record(record: bytes) -> bool:
    if len(record) != _RECORD_SIZE:
        return False
    personality, checksum = struct.unpack_from("<I2xH", record)
    state = checksum
    words = []
    for encrypted in struct.unpack_from("<64H", record, 8):
        state = (state * 0x41C64E6D + 0x6073) & 0xFFFFFFFF
        words.append(encrypted ^ (state >> 16))
    if sum(words) & 0xFFFF != checksum:
        return False
    # The personality selects one of 24 orders for four 32-byte blocks.
    order = _ORDERS[((personality >> 13) & 31) % 24]
    blocks = struct.pack("<64H", *words)
    growth = order.index(0) * 32
    attacks = order.index(1) * 32
    species, item = struct.unpack_from("<HH", blocks, growth)
    moves = struct.unpack_from("<4H", blocks, attacks)
    return (
        1 <= species <= 649
        and (
            species not in (25, 641, 642, 645, 646, 647)
            or blocks[attacks + 24] >> 3 == 0
        )
        and not (
            113 <= item <= 115
            or 120 <= item <= 133
            or 328 <= item <= 503
            or 505 <= item <= 536
            or item in (574, 576, 578, 579)
            or item >= 592
        )
        and 1 <= blocks[growth + 13] <= 164
        and sum(blocks[growth + 16 : growth + 22]) <= 510
        and all(move != 165 and move <= 559 for move in moves)
    )


def _tail() -> bytes:
    tails = set()
    for name in (
        "UNISPY_PKMN_VLDT_RESPONSE_TAIL_HEX",
        "UNISPY_PKMN_VLDT_SIGNATURE_HEX",
    ):
        if name in os.environ:
            value = os.environ[name].strip()
            tail = bytes.fromhex(value) if value else bytes(128)
            if len(tail) != 128 or (value and len(value) != 256):
                raise ValueError("Invalid response tail")
            tails.add(tail)
    if len(tails) > 1:
        raise ValueError("Conflicting response tails")
    return next(iter(tails), bytes(128))
