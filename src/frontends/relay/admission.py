"""Endpoint admission policies. Generic sessions never inspect game payloads."""

import re
from collections.abc import Callable

from core.contracts.relay import Address, CreateRelay

Admission = Callable[[set[Address], Address, bytes], Address | None]


def exact_endpoint(
    pending: set[Address], source: Address, packet: bytes
) -> Address | None:
    return source if source in pending else None


def admission_for(request: CreateRelay) -> Admission:
    label = request.label or ""
    if request.kind != "natneg" or not label.startswith("natneg:"):
        return exact_endpoint
    if not re.fullmatch("natneg:[0-9a-fA-F]{8}", label):
        raise ValueError("Invalid NATNEG label")
    cookie = bytes.fromhex(label[7:])

    def natneg(pending: set[Address], source: Address, packet: bytes) -> Address | None:
        if not (
            len(packet) == 20
            and packet.startswith(bytes.fromhex("fdfc1e666ab2"))
            and 1 <= packet[6] <= 4
            and packet[7] == 7
            and packet[8:12] == cookie
        ):
            return None
        if source in pending:
            return source
        candidates = [addr for addr in pending if addr[0] == source[0]]
        return candidates[0] if len(candidates) == 1 else None

    return natneg
