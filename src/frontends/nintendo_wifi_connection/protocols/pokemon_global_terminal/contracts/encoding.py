import struct

_VIDEO_TEMPLATES = (
    "693612752240",
    "807262491441",
    "149738576472",
    "941763962753",
    "464299734614",
    "951097866355",
    "887444346296",
    "637756761957",
    "267232458978",
    "219179916569",
)


def _video_serial(key: int) -> int:
    # Public video numbers permute the decimal digits of a 12-place sequence.
    digits = list(map(int, f"{key:012d}"))
    template = list(map(int, _VIDEO_TEMPLATES[digits[-1]]))
    shift = (digits[9] + digits[10]) % 10
    if shift + template[1] > 9:
        template[0] -= 1
    template[0] = (template[0] + shift - digits[0]) % 9 or 9
    template[1] = (template[1] + shift) % 10
    for index in range(1, 10):
        template[index + 1] = (template[index + 1] + shift - digits[index]) % 10
    return int("".join(map(str, template)))


def _encode_teams(
    scores: dict[int, int], count: int, start: int, code: str, show_scores: bool
) -> bytes:
    teams = sorted(scores, key=lambda t: (-scores[t], t))[:count]
    for team in range(start, start + count):
        if len(teams) == count:
            break
        if team not in scores:
            teams.append(team)
    result = struct.pack(f"<{count}{code}", *teams)
    if show_scores:
        result += struct.pack(f"<{count}Q", *(scores.get(team, 0) for team in teams))
    return result


def encode(r):
    if r.error:
        return b"\x02\0"
    if r.serial is not None:
        return struct.pack("<2xQ", r.serial)
    if r.video is not None:
        pid, serial, head, body = r.video
        return struct.pack("<2xIQ", pid, serial) + head + body
    if r.items is not None:
        out = bytearray(struct.pack("<2xI", len(r.items)))
        for pid, category, serial, body in r.items:
            out.extend(
                struct.pack("<IIQ", pid, category, serial)
                if category is not None
                else struct.pack("<IQ", pid, serial)
            )
            out.extend(body)
        return bytes(out)
    if r.types is not None:
        return bytes(2) + bytes(r.types) + b"\x1c"
    out = bytearray(2)
    for kind, show_scores, dimensions in r.groups:
        out.extend(struct.pack("<I", kind))
        for scores, (count, start, fmt) in zip(
            dimensions, [(16, 0, "B"), (12, 1, "B"), (20, 1, "H")], strict=True
        ):
            out.extend(_encode_teams(scores, count, start, fmt, show_scores))
    return bytes(out)
