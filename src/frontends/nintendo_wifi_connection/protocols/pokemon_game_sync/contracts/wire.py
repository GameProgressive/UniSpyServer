import binascii
import secrets
from urllib.parse import parse_qsl
from xml.etree import ElementTree as ET

from core.contracts.web_command import WebCommand

_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def game_sync_id(pid: int) -> str:
    checksum = binascii.crc_hqx(pid.to_bytes(4, "little"), 0xFFFF)
    value = pid | checksum << 32
    return "".join(_ALPHABET[(value >> i) & 31] for i in range(0, 50, 5))


def valid_id(value: str) -> bool:
    if len(value) != 10 or any(ch not in _ALPHABET for ch in value):
        return False
    pid = sum(_ALPHABET.index(ch) << (i * 5) for i, ch in enumerate(value)) & 0xFFFFFFFF
    return game_sync_id(pid) == value


def session_token() -> str:
    return secrets.token_hex(16)


def exchange(name, request, path, post):
    data = WebCommand()
    body = request.body
    try:
        data.pairs = parse_qsl(
            request.query, keep_blank_values=True, errors="replace", max_num_fields=32
        )
        if dict(data.pairs).get("p") == "account.createdata":
            value = body.strip(bytes(1)).strip()
            if value.isdigit() and len(value) <= 10:
                data.pid = int(value)
        gsid = dict(data.pairs).get("gsid", "").strip().upper()
        if data.pid is not None and 0 <= data.pid <= 0xFFFFFFFF:
            gsid = game_sync_id(data.pid)
        if not valid_id(gsid):
            gsid = ""
        data.pairs = [(key, gsid if key == "gsid" else v) for key, v in data.pairs]

    except (ValueError, ET.ParseError):
        data.pairs = None
    clean = request.model_copy(update={"query": "", "body": body})
    return post(
        path,
        clean.model_dump(mode="json")
        | data.model_dump(mode="json", exclude={"headers"}),
    )
