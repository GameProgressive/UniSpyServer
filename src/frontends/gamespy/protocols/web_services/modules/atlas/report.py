"""Check GameSpy SDK wire checksums before constructing the REST command."""

import hashlib
from uuid import UUID
from core.contracts.web_services.altas.report import (
    HEADER,
    MAX_REPORT,
    Report,
    decode_snapshot,
)


def validate_snapshot(payload: bytes, connection: UUID) -> Report:
    if not HEADER.size <= len(payload) <= MAX_REPORT:
        raise ValueError("Invalid report size")
    if (
        hashlib.md5(
            payload[:8] + bytes(16) + payload[24:], usedforsecurity=False
        ).digest()
        != payload[8:24]
    ):
        raise ValueError("Invalid report checksum")
    return decode_snapshot(payload, connection)
