"""Statsmaster rules shared by Tony Hawk's Underground and Underground 2.

Category 0 holds lifetime totals, 1..N are maps in client order, and higher
categories are UTC epoch days. The two games use separate sets of rows.
"""

import re
from collections import defaultdict
from collections.abc import Callable
from datetime import date, timedelta

Rows = dict[tuple[int, int], dict]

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
    return number & 0xFFFFFFFF if crc else number


def _players(fields: dict[str, str], count: int) -> dict[int, tuple[str, int, int]]:
    players = {}
    for index in range(8):
        profile = _integer(fields, f"id_{index}")
        present = any(
            f"{key}_{index}" in fields for key in ("pid", "player", "score", "combo")
        )
        if not present and profile <= 0:
            continue
        if index >= count:
            raise ValueError("Player outside configured slots")
        claimed = _integer(fields, f"pid_{index}")
        if claimed == 0:
            continue  # Guest
        if profile <= 0 or claimed != profile or profile in players:
            raise ValueError("Unverified or duplicate player")
        nick = fields.get(f"player_{index}", "Pro-Skater")
        score = _integer(fields, f"score_{index}")
        combo = _integer(fields, f"combo_{index}")
        if not nick or len(nick.encode("utf-16-le")) > 510 or _CONTROL.search(nick):
            raise ValueError("Invalid player name")
        if score < 0 or combo < 0:
            raise ValueError("Missing or negative score or combo")
        players[profile] = (nick, score, combo)
    if not players:
        raise ValueError("No verified players")
    return players


def process(
    package: str, fields: dict[str, str], day: int, load: Callable[[int, int], dict]
) -> None:
    """Accept only server-verified profiles. Validate the entire match before writing."""
    if package not in LEVELS:
        raise ValueError("Unknown THUG package")
    if not _integer(fields, "done", 0):
        return
    mode = _integer(fields, "gametypecrc", crc=True)
    if mode == 0xEC200EAA:
        return
    level = _integer(fields, "mapcrc", crc=True)
    count = _integer(fields, "maxplayers", 8)
    seconds = _integer(fields, "timelimit")
    if (
        level not in LEVELS[package]
        or mode not in _MODES_BY_GAME[package]
        or _integer(fields, "highscore") != 0
        or not 1 <= count <= 8
        or seconds < 0
        or day <= 64
    ):
        raise ValueError("Invalid match metadata or cheats enabled")
    category = LEVELS[package].index(level) + 1
    eligible = mode == _TRICK_ATTACK and seconds == 120
    pending: list[tuple[dict, dict]] = []
    for pid, (nick, score, combo) in _players(fields, count).items():
        saved = [load(pid, key) for key in (0, category, day)]
        general, best, daily = (row.copy() for row in saved)
        for row in saved:
            for key in ("games", "score", "combo"):
                value = row.get(key, 0)
                if type(value) is not int or not 0 <= value <= _MAX_LONG:
                    raise ValueError("Indexed value outside LONG range")
        general["games"] = general.get("games", 0) + 1
        if general["games"] > _MAX_LONG:
            raise ValueError("Game count exceeds LONG range")
        if eligible:
            if score > general.get("score", 0):
                general.update(score=score, nick=nick)
            if score > best.get("score", 0):
                best.update(score=score, score_nick=nick)
            if score > daily.get("score", 0):
                daily.update(score=score, score_level=category, nick=nick)
        if combo > best.get("combo", 0):
            best.update(combo=combo, combo_nick=nick)
        if combo > daily.get("combo", 0):
            daily.update(combo=combo, combo_level=category, nick=nick)
        pending.extend(zip(saved, (general, best, daily), strict=True))
    for original, changed in pending:
        original.update(changed)


def _ratings(rows: Rows, levels: int) -> dict[int, int]:
    """Each map contributes a score percentile and a combo percentile."""
    points: dict[int, float] = {}
    boards: dict[tuple[int, str], list[tuple[int, int]]] = defaultdict(list)
    for (pid, category), row in rows.items():
        if category == 0:
            points[pid] = min(row.get("games", 0), 500)
        elif 1 <= category <= levels:
            for key in ("score", "combo"):
                if row.get(key, 0) > 0:
                    boards[category, key].append((row[key], pid))
    for category in range(1, levels + 1):
        for key in ("score", "combo"):
            scores = sorted(boards[category, key])
            worse = 0
            for index, (score, pid) in enumerate(scores):
                if index and score != scores[index - 1][0]:
                    worse = index
                if pid in points:
                    points[pid] += (
                        100 if len(scores) == 1 else 100 * worse / (len(scores) - 1)
                    )
    return {pid: round(value) for pid, value in points.items()}


def persistent(package: str, rows: Rows, pid: int, category: int) -> dict[str, int]:
    """Build the public read-only GETPD record for this profile and category."""
    if package not in LEVELS or (pid, category) not in rows:
        return {}
    prefix = "THUG2" if package == "thug2" else ""
    if category == 0:
        return {prefix + "Rating": _ratings(rows, len(LEVELS[package]))[pid]}
    if not 1 <= category <= len(LEVELS[package]):
        return {}
    row = rows[pid, category]
    # The original recording threshold is strictly greater than one.
    return {
        prefix + label: row[key]
        for key, label in (("score", "HighScore"), ("combo", "HighCombo"))
        if row.get(key, 0) > 1
    }


def _line(score: int, rating: int, nick: str) -> str:
    if not nick or _CONTROL.search(nick):
        return ""
    return f"{score}:{rating}:{nick}\n"


def render(package: str, rows: Rows, day: int, page: str) -> str | None:
    """Build a published Statsmaster text page without modifying stored rows."""
    if package not in LEVELS or page not in (
        "ratings.txt",
        "hs_at.txt",
        "bc_at.txt",
        "hs_mo.txt",
        "bc_mo.txt",
    ):
        return None
    levels = LEVELS[package]
    ratings = _ratings(rows, len(levels))
    if page == "ratings.txt":
        order = sorted(ratings, key=lambda pid: (-ratings[pid], pid))
        return "".join(
            _line(
                rows[pid, 0].get("score", 0), ratings[pid], rows[pid, 0].get("nick", "")
            )
            for pid in order[:50]
        )
    metric = "score" if page.startswith("hs") else "combo"
    recent = page.endswith("_mo.txt")
    output = []
    if recent:
        start = date(1970, 1, 1) + timedelta(days=day - 7)
        output.append(f"{start.month}/{start.day}/{start.year}\n")
    entries: dict[int, list[tuple[int, int, int, str]]] = defaultdict(list)
    for (pid, category), row in rows.items():
        value = row.get(metric, 0)
        if recent:
            if not day - 7 < category <= day or value <= 0:
                continue
            level = row[metric + "_level"]
            nick = row.get("nick", "")
        elif 1 <= category <= len(levels):
            level = category
            nick = row.get(metric + "_nick", "")
        else:
            continue
        entries[level].append((-value, pid, category, nick))
    for level, crc in enumerate(levels, 1):
        output.append(f"Level:{crc}\n")
        for negative_value, pid, _, nick in sorted(entries[level])[:50]:
            output.append(_line(-negative_value, ratings.get(pid, 0), nick))
    return "".join(output)
