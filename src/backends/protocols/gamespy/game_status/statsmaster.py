"""Process final, authenticated GameStats reports with native Python rules."""

import hashlib
import hmac
import json
import os
import re
from collections.abc import Callable
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backends.library.database.gamespy import GameStatusSnapShot, Profiles, Users
from backends.library.database.statsmaster import StatsProcessor, StatsScore

_HANDICAPS = (
    12,
    34,
    56,
    78,
    101,
    126,
    151,
    177,
    206,
    239,
    273,
    315,
    366,
    446,
    471,
    715,
)
_LOAD = Callable[[int, int], dict]


def game_proof(challenge: str, secret: str) -> str:
    value = 0
    for byte in challenge.encode("ascii"):
        value = (value * -1664117991 + byte) & 0xFFFFFFFF
    if value >= 2**31:
        value -= 2**32
    return hashlib.md5(f"{value}{secret}".encode()).hexdigest()


def player_proof(value: int, secret: str) -> str:
    challenge = bytes(
        ord(ch) + 17 + i for i, ch in enumerate(f"{value & 0xFFFFFFFF:08x}")
    )
    return hashlib.md5(secret.encode() + challenge).hexdigest()


@lru_cache(maxsize=1)
def _profile_keys(path: str) -> dict[str, str]:
    """Optional operator-managed GameStats credentials, loaded once per worker."""
    try:
        keys = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise RuntimeError("Cannot load GameStats key file") from None
    if not isinstance(keys, dict) or any(
        not pid.isdecimal() or not isinstance(secret, str) or not secret
        for pid, secret in keys.items()
    ):
        raise RuntimeError("Invalid GameStats key file")
    return keys


def _verified(db: Session, row: GameStatusSnapShot) -> dict[str, str]:
    raw = row.game_data.get("snapshot")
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
        fields[key] = parts[index + 1]
    # Never accept client-supplied resolved profile IDs.
    fields = {k: v for k, v in fields.items() if not k.startswith("id_")}
    challenge = row.game_data.get("challenge")
    if row.connection_id == 0:
        # Some legacy titles send connid 0 with no proof of an offline game.
        if (
            not isinstance(challenge, str)
            or int(challenge) != int(row.session_key) ^ 0x38F371E6
        ):
            raise ValueError("unverified offline game")
        value = int(challenge)
    else:
        if challenge is not None:
            raise ValueError("unexpected challenge")
        value = row.connection_id ^ 0x38F371E6
    players: dict[str, int] = {}
    for key, text in fields.items():
        if key.startswith("pid_"):
            if not re.fullmatch(r"pid_[0-9]{1,3}", key) or int(key[4:]) >= 256:
                raise ValueError("invalid player index")
            pid = int(text)
            if pid == 0:
                continue
            if not 0 < pid < 2**31:
                raise ValueError("invalid profile")
            players[key[4:]] = pid
    if not players:
        raise ValueError("missing player")
    key_file = os.environ.get("UNISPY_GAMESTATS_KEYS_FILE")
    keys = _profile_keys(key_file) if key_file else None
    secrets = {
        pid: keys.get(str(pid)) if keys is not None else password
        for pid, password in db.execute(
            select(Profiles.id, Users.password)
            .join(Users)
            .where(
                Profiles.id.in_(players.values()),
                Users.deleted.is_(False),
                Users.banned.is_(False),
            )
            .with_for_update(read=True, key_share=True, of=Profiles)
        )
    }
    for slot, pid in players.items():
        proof = fields.pop(f"auth_{slot}", "").lower()
        secret = secrets.get(pid)
        if (
            not secret
            or not proof.isascii()
            or not hmac.compare_digest(player_proof(value, secret), proof)
        ):
            raise ValueError("unverified player")
        fields[f"id_{slot}"] = str(pid)
    fields["done"] = "1"
    return {k: v for k, v in fields.items() if not k.startswith("auth_")}


def _validated_report(db: Session, row: GameStatusSnapShot) -> dict[str, str] | None:
    # Freeze the server-verified identities at receipt, even while scoring is
    # paused. Password/key changes must never alter a previous match on replay.
    meta = row.game_data
    if "verified" in meta:
        cached = meta["verified"]
        if not isinstance(cached, dict):
            return None
        pids = {int(v) for k, v in cached.items() if k.startswith("id_")}
        existing = db.scalars(
            select(Profiles.id)
            .where(Profiles.id.in_(pids))
            .with_for_update(read=True, key_share=True)
        )
        return cached if pids and pids == set(existing) else None
    try:
        report = _verified(db, row)
    except ValueError:
        report = None
    row.game_data = {**meta, "verified": report}
    return report


def _track(package: str, fields: dict[str, str], load: _LOAD) -> None:
    event = int(fields.get("event", "0"))
    if event not in (1, 2, 3):
        raise ValueError("invalid event")
    ids, times = [], []
    for i in range(1 if package == "st_highscore" else 2):
        pid = int(fields.get(f"id_{i}", "0"))
        time = int(fields.get(f"time_{i}", "0"))
        if not (0 < time < 2**31 and pid > 0) or pid in ids:
            raise ValueError("invalid competitor or time")
        ids.append(pid)
        times.append(time)
    if package == "st_highscore":
        record = load(ids[0], event)
        record["played"] = record.get("played", 0) + 1
        record["best"] = min(times[0], record.get("best", times[0]))
        return
    for category in (0, event):
        pair = [load(pid, category) for pid in ids]
        a, b = (record.get("rating", 1400) for record in pair)
        handicap = sum(abs(a - b) >= limit for limit in _HANDICAPS)
        outcome = (times[0] < times[1]) - (times[0] > times[1])
        change = 16 * outcome + (-handicap if a > b else handicap)
        for record, rating, result in (
            (pair[0], a + change, outcome),
            (pair[1], b - change, -outcome),
        ):
            key = {1: "won", -1: "lost", 0: "tied"}[result]
            record["rating"] = rating
            record[key] = record.get(key, 0) + 1


def _apply(db: Session, row: GameStatusSnapShot, processor: StatsProcessor) -> None:
    changes: dict[tuple[int, int], dict] = {}
    game = row.game_name

    def load(profile: int, category: int) -> dict:
        key = (profile, category)
        if key not in changes:
            score = db.get(StatsScore, (game, category, profile))
            changes[key] = dict(score.values_json) if score else {}
        return changes[key]

    fields = _validated_report(db, row)
    meta = row.game_data
    try:
        if fields is None:
            raise ValueError("unverified report")
        if processor.package in ("thug", "thug2"):
            from . import thug

            day = int(row.update_time.replace(tzinfo=UTC).timestamp() // 86400)
            thug.process(processor.package, fields, day, load)
        else:
            _track(processor.package, fields, load)
    except ValueError:
        row.game_data = {**meta, "stats": "rejected"}
        return
    for (pid, category), values in changes.items():
        score = db.get(StatsScore, (game, category, pid))
        if score is None:
            score = StatsScore(game_name=game, category=category, profile_id=pid)
            db.add(score)
        score.values_json = values
    row.game_data = {**meta, "stats": "processed"}


def process(db: Session, row: GameStatusSnapShot) -> None:
    """A game lock serializes rating changes and rebuilds, even across workers."""
    if not row.game_data.get("done") or row.game_data.get("stats"):
        return
    processor = db.get(
        StatsProcessor, row.game_name, with_for_update=True, populate_existing=True
    )
    if processor is None:
        return
    # Assign the replay order only after taking the title lock.
    row.update_time = datetime.now(UTC).replace(tzinfo=None)
    if not processor.enabled:
        pending = _validated_report(db, row) is not None
        row.game_data = {**row.game_data, "stats": "pending" if pending else "rejected"}
        return
    _apply(db, row, processor)


def rebuild(
    db: Session, game: str, exclude: int | None = None, restore: int | None = None
) -> int:
    processor = db.get(
        StatsProcessor, game, with_for_update=True, populate_existing=True
    )
    if not processor:
        raise ValueError("no processor for game")
    query = (
        select(GameStatusSnapShot)
        .where(
            GameStatusSnapShot.game_name == game,
            GameStatusSnapShot.game_data["done"].astext == "true",
        )
        .order_by(GameStatusSnapShot.update_time, GameStatusSnapShot.id)
    )
    if exclude is not None or restore is not None:
        target = db.scalar(
            query.where(
                GameStatusSnapShot.id == (exclude if exclude is not None else restore)
            )
        )
        if not target:
            raise ValueError("unknown final report")
        target.game_data = {**target.game_data, "excluded": exclude is not None}
    db.execute(delete(StatsScore).where(StatsScore.game_name == game))
    count = 0
    for row in db.scalars(query.execution_options(yield_per=100)):
        if row.game_data.get("excluded"):
            row.game_data = {**row.game_data, "stats": "excluded"}
        else:
            _apply(db, row, processor)
            count += int(row.game_data["stats"] == "processed")
        db.flush()
    return count


def _skaters(db: Session, game: str) -> dict[tuple[int, int], dict]:
    day = int(datetime.now(UTC).timestamp() // 86400)
    return {
        (r.profile_id, r.category): r.values_json
        for r in db.scalars(
            select(StatsScore).where(
                StatsScore.game_name == game,
                (StatsScore.category <= 64) | (StatsScore.category > day - 7),
            )
        )
    }


def persistent(db: Session, game: str, pid: int, index: int) -> dict[str, int] | None:
    from . import thug

    config = db.get(StatsProcessor, game)
    if not config or not config.enabled or config.package not in ("thug", "thug2"):
        return None
    return thug.persistent(config.package, _skaters(db, game), pid, index)


def render(db: Session, game: str, page: str, pid: str = "") -> str | None:
    config = db.get(StatsProcessor, game)
    if not config or not config.enabled:
        return None
    if config.package in ("thug", "thug2"):
        from . import thug

        day = int(datetime.now(UTC).timestamp() // 86400)
        return thug.render(config.package, _skaters(db, game), day, page)
    if config.package == "st_highscore" and re.fullmatch(r"top_[123]\.txt", page):
        from sqlalchemy import func

        best = db.scalar(
            select(func.min(StatsScore.values_json["best"].as_integer())).where(
                StatsScore.game_name == game, StatsScore.category == int(page[4])
            )
        )
        return str(best or 0)
    ratings = config.package == "st_rank"
    if page != ("playerratings.asp" if ratings else "playertimes.asp"):
        return None
    if not re.fullmatch(r"[0-9]{1,10}", pid) or not 0 < int(pid) < 2**31:
        return ""
    values = {
        r.category: r.values_json
        for r in db.scalars(
            select(StatsScore).where(
                StatsScore.game_name == game, StatsScore.profile_id == int(pid)
            )
        )
    }
    field, default = ("rating", 1400) if ratings else ("best", 0)
    return "".join(
        f"{values.get(c, {}).get(field, default)}\n"
        for c in range(0 if ratings else 1, 4)
    )
