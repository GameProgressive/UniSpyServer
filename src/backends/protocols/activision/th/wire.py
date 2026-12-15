"""Tony Hawk Underground native HTTP formats and Neversoft CRC."""

import re
import struct
import zlib
from dataclasses import dataclass
from email.message import Message
from email.parser import HeaderParser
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


def motd(format: str, message: str, server_ip: int = 0, tail: bytes = b"") -> bytes:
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
    return bytes(byte ^ 0x6D for byte in packet)


def multipart(content_type: str, data: bytes) -> tuple[dict[str, bytes], bytes, bytes]:
    message = Message()
    message["Content-Type"] = content_type
    boundary = message.get_boundary()
    if (
        message.get_content_type() != "multipart/form-data"
        or not boundary
        or not re.fullmatch(r"[!-~]{1,70}", boundary)
        or len(data) > MAX_REQUEST
    ):
        raise ValueError("Invalid form-data")
    marker = b"--" + boundary.encode("ascii")
    if not data.startswith(marker + b"\r\n"):
        raise ValueError("Missing boundary")
    # Split only at full delimiter lines, leaving binary payloads untouched.
    parts = re.split(
        rb"\r\n" + re.escape(marker) + rb"(?=\r\n|--(?:\r\n)?$)",
        b"\r\n" + data,
        maxsplit=26,
    )
    if len(parts) > 26 or parts[-1] not in (b"--", b"--\r\n"):
        raise ValueError("Malformed form or too many fields")
    fields: dict[str, bytes] = {}
    file: tuple[bytes, bytes] | None = None
    for part in parts[1:-1]:
        head, sep, body = part[2:].partition(b"\r\n\r\n")
        if not sep or len(head) > 8192:
            raise ValueError("Invalid part headers")
        headers = HeaderParser().parsestr(head.decode("latin-1"))
        name = headers.get_param("name", header="Content-Disposition")
        if (
            headers.defects
            or headers.get_content_disposition() != "form-data"
            or not isinstance(name, str)
        ):
            raise ValueError("Missing field name")
        if name == "filename":
            filename = headers.get_filename()
            if file is not None or not filename or len(body) > MAX_FILE:
                raise ValueError("Invalid file part")
            file = filename.encode("latin-1"), body
        elif len(body) > 1024 or fields.setdefault(name, body) != body:
            # The game may submit two identical filetype fields.
            raise ValueError("Invalid text field")
    if not file:
        raise ValueError("Missing file")
    return fields, *file


@dataclass(frozen=True)
class Upload:
    filetype: str
    filename: str
    player: str
    description: str
    uniqueid: str
    checksum: int
    metadata: dict[str, str]

    @classmethod
    def parse(cls, fields: dict[str, bytes], filename: bytes, body: bytes) -> "Upload":
        fields = fields.copy()
        filetype = fields.pop("filetype", b"").decode("ascii")
        stem = filename.rsplit(b".", 1)[0]
        if (
            filetype not in _METADATA
            or len(filename) > 63
            or not 1 <= len(stem) <= 23
            or _CONTROL.search(filename)
            or re.search(rb"[/\\:]", filename)
        ):
            raise ValueError("Invalid file type or name")
        details = {}
        for name, limit in (("player", 15), ("description", 255), ("uniqueid", 128)):
            data = fields.pop(name, None)
            if (
                data is None
                or len(data) > limit
                or b":" in data
                or _CONTROL.search(data)
                or (not data and name != "description")
            ):
                raise ValueError("Invalid identity or description")
            details[name] = _decode(data)
        crc = fields.pop("checksum", b"")
        if (
            not re.fullmatch(rb"[+-]?[0-9]+", crc)
            or not -(1 << 31) <= int(crc) < 1 << 32
        ):
            raise ValueError("Invalid checksum")
        expected = int(crc) & 0xFFFFFFFF
        if not 1 <= len(body) <= MAX_FILE or checksum(body) != expected:
            raise ValueError("Invalid file checksum or size")
        metadata = {}
        for key in _METADATA[filetype]:
            value = fields.pop(key, b"").decode("ascii")
            hexadecimal = key == "tod_script"
            pattern = r"0x[0-9a-fA-F]+" if hexadecimal else r"[0-9]+"
            maximum = {
                "width": 9999,
                "height": 9999,
                "is_male": 1,
                "tod_script": 0xFFFFFFFF,
            }.get(key, 0x7FFFFFFF)
            if (
                len(value) > 15
                or not re.fullmatch(pattern, value)
                or int(value, 16 if hexadecimal else 10) > maximum
            ):
                raise ValueError("Invalid vault metadata")
            metadata[key] = value
        fields.pop("dblog", None)
        if fields:
            raise ValueError("Unexpected upload fields")
        return cls(
            filetype, _decode(stem), checksum=expected, metadata=metadata, **details
        )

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
