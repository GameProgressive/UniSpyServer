"""Tony Hawk Underground native HTTP formats and Neversoft CRC."""

import re
import struct
import zlib
from dataclasses import dataclass
from urllib.parse import unquote_to_bytes

HOST = "www.thugonline.com"
HOST2 = "www.thug2online.com"
UPLOAD = "/cgi-bin/upload2.pl"
MAX_FILE = 80 * 1024
MAX_REQUEST = MAX_FILE + 16 * 1024
MAX_LIST = 99999
COMPONENT = re.compile(r"[A-Za-z0-9_-]{1,23}")
_METADATA = {
    "cap": (
        "width",
        "height",
        "num_pieces",
        "num_gaps",
        "num_goals",
        "theme",
        "tod_script",
    ),
    "cas": ("is_male",),
    "cag": ("num_goals",),
    "cat": ("score",),
}
_CONTROL = re.compile(rb"[\x00-\x1f\x7f]")
_ESCAPE = "\ue000"


def _decode(data: bytes) -> str:
    # Preserve arbitrary console bytes in PostgreSQL JSON text, including invalid
    # UTF-8. The marker is doubled when it occurs literally.
    raw = data.decode("utf-8", "surrogateescape").replace(_ESCAPE, _ESCAPE * 2)
    return re.sub(r"[\udc80-\udcff]", lambda m: _ESCAPE + chr(ord(m[0]) - 0xDC00), raw)


def _encode(value: str, limit: int | None = None) -> bytes:
    raw = re.sub(
        _ESCAPE + "([" + _ESCAPE + "\x80-\xff])",
        lambda m: _ESCAPE if m[1] == _ESCAPE else chr(ord(m[1]) + 0xDC00),
        value,
    )
    if limit is None:
        return raw.encode("utf-8", "surrogateescape")
    result = bytearray()
    for character in raw:
        chunk = character.encode("utf-8", "surrogateescape")
        if len(result) + len(chunk) > limit:
            break
        result.extend(chunk)
    return bytes(result)


def normalize_host(value: str) -> str:
    host, sep, port = value.lower().partition(":")
    if (
        host not in (HOST, HOST2)
        or sep
        and (not re.fullmatch(r"[0-9]{1,5}", port) or int(port) > 65535)
    ):
        raise ValueError("Invalid host")
    return host


def normalize_path(value: str) -> str:
    raw = unquote_to_bytes(value)
    path = _decode(raw)
    if (
        not path.startswith("/")
        or len(path.encode()) > 256
        or b"\\" in raw
        or _CONTROL.search(raw)
        or any(part in ("", ".", "..") for part in path.split("/")[1:])
    ):
        raise ValueError("Invalid path")
    return path


def checksum(data: bytes) -> int:
    # The client omits CRC32's final XOR.
    return zlib.crc32(data.lower().replace(b"/", b"\\")) ^ 0xFFFFFFFF if data else 0


def _signed(value: int) -> int:
    return value - (1 << 32) if value >= 1 << 31 else value


def motd_content(
    format: str, message: str, server_ip: int = 0, tail: bytes = b""
) -> bytes:
    if not re.fullmatch(r"[ -~]+", message) or not 0 <= server_ip < 1 << 32:
        raise ValueError("Invalid MOTD")
    if format == "thug":
        payload = f"{server_ip} {message}".encode()
        packet = str(_signed(checksum(payload))).encode() + b" " + payload
        if tail or len(packet) >= 1024:
            raise ValueError("Invalid text MOTD size or tail")
        return packet
    if format != "thug2":
        raise ValueError("Unknown MOTD format")
    payload = message.encode() + bytes(4 - len(message) % 4) + tail
    if len(payload) + 8 > 25600:
        raise ValueError("Oversized binary MOTD")
    packet = struct.pack("<II", checksum(payload), len(payload)) + payload
    return packet


@dataclass(frozen=True)
class Upload:
    filetype: str
    filename: str
    player: str
    description: str
    uniqueid: str
    checksum: int
    metadata: dict[str, str]

    def listing(self, filename: str, *, published: bool, size: int) -> bytes:
        signed = _signed(self.checksum)
        if not published:
            prefix = f"{filename}:{self.player}:{size}:{signed}:"
            return _encode(prefix) + _encode(self.description, 20) + b"\r\n"
        pieces = [filename, self.filename, self.player]
        meta = self.metadata
        if self.filetype == "cap":
            pieces += [
                f"{meta['width']}x{meta['height']}",
                meta["num_pieces"],
                meta["num_gaps"],
                meta["num_goals"],
                meta["theme"],
                str(_signed(int(meta["tod_script"], 16))),
            ]
        else:
            pieces.extend(meta[key] for key in _METADATA[self.filetype])
        pieces += [str(signed), self.description]
        return _encode(":".join(pieces)) + b"\r\n"


from core.contracts.gateway import Message as Contract


class Command(Contract):
    upload: Upload | None = None
