import re

from core.contracts.game_status.requests import Match, Participant

LEVELS = {
    "thug": (
        4140311252,
        1920361226,
        3614576105,
        3994837967,
        966513896,
        219087401,
        161763016,
        2646045308,
        2568704857,
        1941864084,
        2818523467,
        2359493637,
    ),
    "thug2": (
        1435058265,
        706189655,
        3450844240,
        3401740361,
        4233638894,
        2258818651,
        4088099755,
        2568704857,
        3673793411,
        1886975596,
        3431431207,
        203934302,
        1395431902,
        3568600337,
        2352138081,
    ),
}
_TRICK_ATTACK = 0x30C2FFA3
_MODES = {
    _TRICK_ATTACK,
    0x5E2EA50C,
    0x1498240A,
    0xC50AFFD0,
    0xF9D5D933,
    0x6EF8FDA0,
    0x6C5FF266,
    0xBFF33600,
}
_MODES_BY_GAME = {"thug": _MODES, "thug2": _MODES | {0x10F84276, 0xFC13B531}}
_MAX_LONG = 2**31 - 1
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def _integer(
    fields: dict[str, str], key: str, default: int = -1, *, crc: bool = False
) -> int:
    if key not in fields:
        return default
    value = fields[key]
    if not isinstance(value, str) or not re.fullmatch(r"[+-]?[0-9]+", value):
        raise ValueError(f"Invalid {key}")
    number = int(value)
    if not -(2**31) <= number <= (0xFFFFFFFF if crc else _MAX_LONG):
        raise ValueError(f"Out of range {key}")
    return number


def public_values(package, values):
    prefix = "THUG2" if package == "thug2" else ""
    labels = {"rating": "Rating", "score": "HighScore", "combo": "HighCombo"}
    return {prefix + labels[key]: v for key, v in values.items()}


def normalize(fields):
    fields = dict(fields)
    for key in ("gametypecrc", "mapcrc"):
        if key in fields:
            fields[key] = str(_integer(fields, key, crc=True) & 0xFFFFFFFF)
    capacity = _integer(fields, "maxplayers", 8)

    players = []
    for key, value in fields.items():
        if not key.startswith("pid_"):
            continue
        if not re.fullmatch(r"pid_[0-9]{1,3}", key):
            raise ValueError("Invalid slot")
        slot = key[4:]
        if "gametypecrc" in fields and int(slot) >= capacity:
            raise ValueError("Invalid slot")
        pid = _integer(fields, key)
        if not pid:
            continue
        players.append(
            Participant(
                slot=int(slot),
                profile=pid,
                nick=fields.get("player_" + slot, "Pro-Skater"),
                score=_integer(fields, "score_" + slot),
                combo=_integer(fields, "combo_" + slot),
                time=_integer(fields, "time_" + slot),
            )
        )
    mode = _integer(fields, "gametypecrc", crc=True)
    level = _integer(fields, "mapcrc", crc=True)
    categories = {
        name: values.index(level) + 1
        for name, values in LEVELS.items()
        if level in values and mode in _MODES_BY_GAME[name]
    }
    return Match(
        players=players,
        event=_integer(fields, "event", 0),
        categories=categories,
        skip=mode == 0xEC200EAA,
        capacity=capacity,
        seconds=_integer(fields, "timelimit"),
        standard=_integer(fields, "highscore") == 0,
        trick_attack=mode == _TRICK_ATTACK,
    )
