"""Gen V random matchup and GTS soft validation of encrypted party records."""

import os
import struct
from itertools import permutations

from sqlalchemy.orm import Session

from core.contracts.dwc.http import Request, Response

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


def handle(db: Session, request: Request) -> Response:
    if request.path != "/pokemon/validate":
        return Response(status=404)
    if request.method != "POST":
        return Response(status=405)
    token, _, payload = request.body.partition(b"\0")
    try:
        token.decode("utf-8")
    except UnicodeDecodeError:
        return Response(status=400)
    if payload[:2] not in (b"\0\0", b"\0\1") or (len(payload) - 2) % _RECORD_SIZE:
        return Response(status=400)
    try:
        tail = _tail()
    except ValueError:
        return Response(status=503)
    results = bytearray([0])
    for pos in range(2, len(payload), _RECORD_SIZE):
        valid = valid_record(payload[pos : pos + _RECORD_SIZE])
        if not valid:
            results[0] = 1
        results.extend(bytes(4) if valid else b"\0\0\0\x3c")
    return Response(body=bytes(results) + tail, headers={"Content-Type": "text/plain"})
