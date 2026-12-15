def checksum(payload: bytes) -> bytes:
    value = 0
    for byte in payload:
        value = (((value << 1) | (value >> 31)) + byte) & 0xFFFFFFFF
    return value.to_bytes(4, "big")
