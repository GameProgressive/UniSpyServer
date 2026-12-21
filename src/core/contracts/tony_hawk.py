"""Tony Hawk Underground catalog and upload metadata."""

import re
from dataclasses import dataclass
from urllib.parse import unquote_to_bytes
from .gateway import Message as Contract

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


@dataclass(frozen=True)
class Upload:
    filetype: str
    filename: str
    player: str
    description: str
    uniqueid: str
    checksum: int
    metadata: dict[str, str]


class Command(Contract):
    storage_name: str = ""
    public_line: bytes = b""
    review_line: bytes = b""
    upload: Upload | None = None
