"""GameStats fields used at ingress and for rebuilding historical rows."""


def fields_for(raw: object) -> dict[str, str]:
    if not isinstance(raw, str) or len(raw) > 1024 * 1024 or "\x00" in raw:
        raise ValueError("invalid snapshot")
    parts = raw.removeprefix("\x01").split("\x01")
    if len(parts) % 2 and not parts[-1]:
        parts.pop()
    if not parts or len(parts) % 2 or len(parts) > 8192:
        raise ValueError("invalid field count")
    fields: dict[str, str] = {}
    for index in range(0, len(parts), 2):
        key = parts[index].lower()
        if not key or key in fields:
            raise ValueError("duplicate or missing field")
        value = parts[index + 1]
        if key.startswith("player_") and len(value.encode("utf-16-le")) > 510:
            raise ValueError("Invalid player name")
        fields[key] = value
    return fields
