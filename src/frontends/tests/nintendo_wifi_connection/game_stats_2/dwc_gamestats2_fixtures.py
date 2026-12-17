import base64
import struct

_SALT = b"A" * 20

_KEY = _SALT.decode() + "0001966100001a2b00fffffb89abcdef"


def _packet(
    pid: int, value: int, params: bytes, *, v2=True, region=4, category=1
) -> str:
    data = struct.pack("<IIiI", region, category, value, len(params)) + params
    if v2:
        data = struct.pack("<I", len(data)) + data
    data = struct.pack("<I", pid) + data
    state = sum(data) % 65536 * 65537
    result = bytearray(struct.pack(">I", sum(data) ^ 0x89ABCDEF))
    for byte in data:
        state = (state * 0x19661 + 0x1A2B) % 0xFFFFFB
        result.append(byte ^ (state >> 16))
    return base64.urlsafe_b64encode(result).decode()


def _query(pid=20, mode=1, *, sort=1, limit=3, since=0, friends=(), **kwargs) -> str:
    values = (sort, since) if mode == 0 else (sort, limit, since, *friends)
    return _packet(pid, mode, struct.pack(f"<{len(values)}I", *values), **kwargs)
