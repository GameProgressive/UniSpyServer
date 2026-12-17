"""Nintendo DWC forms use a modified Base64 alphabet and platform-specific text."""

from base64 import b64decode, b64encode
from collections.abc import Mapping
from urllib.parse import parse_qsl

_DECODE = str.maketrans("*?->.", "=//++")
_ENCODE = bytes.maketrans(b"+/=", b".-*")


def _decode_bytes(value: str) -> bytes:
    encoded = value.strip().translate(_DECODE).encode("ascii")
    data = b64decode(encoded, validate=True)
    # Python accepts nonzero trailing bits and some redundant padding.
    if b64encode(data) != encoded:
        raise ValueError("Non-canonical DWC base64")
    return data


def _decode_text(data: bytes) -> str:
    if data and len(data) % 2 == 0:
        # Older clients omit the platform flag for some wide ASCII fields.
        if not any(data[::2]):
            return data.decode("utf-16-be")
        if not any(data[1::2]):
            return data.decode("utf-16-le")
    return data.decode("utf-8", errors="replace").strip("\x00")


def decode_dwc_value(value: str) -> str:
    return _decode_text(_decode_bytes(value))


def _wide_codec(platform: str | bytes | None, key: str) -> str | None:
    if platform in ("0", b"0") and key in {"devname", "ingamesn"}:
        return "utf-16-le"
    if platform in ("1", b"1") and key == "ingamesn":
        return "utf-16-be"
    return None


def decode_dwc_form(body: bytes) -> dict[str, str]:
    fields = parse_qsl(body.decode("utf-8"), keep_blank_values=True, max_num_fields=128)
    for key, value in fields:
        if len(key.encode()) > 64 or len(value.encode()) > 16384:
            raise ValueError("DWC form field too long")
    # Resolve the final unitcd first, since it may appear after a name.
    platform = decode_dwc_value(dict(fields).get("unitcd", ""))
    result: dict[str, str] = {}
    for key, value in fields:
        data = _decode_bytes(value)
        if codec := _wide_codec(platform, key):
            result[key] = data.decode(codec)
        elif key == "passwd":
            # Credentials must not lose NULs or use the display-text heuristics.
            result[key] = data.decode("utf-8", errors="replace")
        else:
            result[key] = _decode_text(data)
    return result


def encode_dwc_form(fields: Mapping[str, str | bytes]) -> bytes:
    """Encode platform strings or use raw bytes verbatim."""
    parts = []
    platform = fields.get("unitcd")
    for key, value in fields.items():
        data = (
            value.encode(_wide_codec(platform, key) or "utf-8")
            if isinstance(value, str)
            else value
        )
        parts.append(key.encode("ascii") + b"=" + b64encode(data).translate(_ENCODE))
    return b"&".join(parts) + b"\r\n"
