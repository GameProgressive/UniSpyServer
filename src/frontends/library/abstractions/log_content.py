"""Display protocol fields without logging credentials or private message bodies."""

import json
import re

from core.contracts.http_data import HttpData

_VISIBLE = frozenset(
    "id userid profileid subprofileid namespaceid partnerid productid gamename "
    "gameid nick uniquenick command status code port clientport version sdkrevision "
    "numplayers maxplayers op operationid commandname lc bdy blk count index limit offset result success".split()
)


def _value(key: str, value: object) -> object:
    if key.lower().replace("_", "") in _VISIBLE and isinstance(value, (str, int, float)):
        return value[:128] if isinstance(value, str) else value
    return "<redacted>"


def fields(data: object) -> str:
    if not isinstance(data, dict):
        return "<redacted>"
    result = {}
    for key, value in list(data.items())[:40]:
        if not isinstance(key, str) or not re.fullmatch(r"\w{1,48}", key):
            continue
        if key in ("info", "data", "result") and isinstance(value, dict):
            result[key] = {k: _value(k, v) for k, v in list(value.items())[:40]
                           if isinstance(k, str) and re.fullmatch(r"\w{1,48}", k)}
        else:
            result[key] = _value(key, value)
    return json.dumps(result, ensure_ascii=False)


def packet(data: object) -> str:
    if isinstance(data, HttpData):
        return f"{(data.path or '').split('?')[0]!r} ({len(data.body)} chars)"
    if isinstance(data, bytes):
        data = data.decode("utf-8", "replace")
    if not isinstance(data, str):
        return "<redacted>"
    if data.startswith("\\"):
        parts = data[:2048].split("\\")
        # Some GP replies omit the empty value after the command name.
        start = 2 if parts[1] in {"nur", "rar", "ka"} and parts[2:3] != [""] else 1
        for i in range(start, len(parts), 2):
            key = parts[i]
            if not re.fullmatch(r"[A-Za-z0-9_]{1,48}", key):
                return "<redacted>"
            if i + 1 < len(parts) and parts[i + 1]:
                parts[i + 1] = str(_value(key, parts[i + 1]))
        return "\\".join(parts).replace("\r", r"\r").replace("\n", r"\n")
    if data.startswith("{"):
        try:
            return fields(json.loads(data))
        except (ValueError, RecursionError):
            return "<redacted>"
    command = data.split(maxsplit=1)
    if command and re.fullmatch(r"[A-Za-z]{2,20}", command[0]):
        return f"{command[0]} <redacted>"
    return f"<{len(data)} chars>"


class BackendLog(str):
    """Already filtered backend summary."""
