"""ATLAS StandardELO for player placement reports."""

from collections import Counter
from math import copysign, floor
from uuid import UUID

from core.contracts.web_services.altas.report import Report
from core.settings import runtime_options


def placement_key(game: int, version: int) -> int | None:
    # Bind the SDK key to a specific title and report schema.
    entries = runtime_options.get("UNISPY_ATLAS_FFA_PLACE_KEYS", "")
    keys: dict[tuple[int, int], int] = {}
    for entry in entries.split():
        title, revision, key = map(int, entry.split(":"))
        if not 0 <= key <= 65535 or (title, revision) in keys:
            raise ValueError("Invalid ATLAS placement binding")
        keys[title, revision] = key
    return keys.get((game, version))


def expected(left: float, right: float, scale: float = 400) -> float:
    exponent = (right - left) / scale
    return 0.0 if exponent > 308 else 1 / (1 + 10**exponent)


def rounded(delta: float) -> int:
    return int(copysign(floor(abs(delta) + 0.5), delta))


def placements(
    report: Report,
    key: int,
    ratings: dict[UUID, int],
    factors: dict[UUID, float] | None = None,
    scale: float = 400,
) -> dict[UUID, int]:
    count = len(report.players)
    if (
        not 3 <= count <= 256
        or report.teams
        or any(p.team for p in report.players.values())
    ):
        raise ValueError("Invalid FFA roster")
    places: dict[UUID, int] = {}
    sizes: dict[int, int] = {}
    for cid, player in report.players.items():
        raw = player.values.get(key)
        if not isinstance(raw, bytes):
            raise ValueError("Missing FFA placement")
        rank, separator, tied = raw.partition(b"t")
        if not rank.isdigit() or (separator and not tied.isdigit()):
            raise ValueError("Invalid FFA placement")
        place, size = int(rank), int(tied or b"1")
        if (
            not 1 <= place <= count
            or not 1 <= size <= count
            or (separator and size == 1)
        ):
            raise ValueError("Invalid FFA rank or tie size")
        if sizes.setdefault(place, size) != size:
            raise ValueError("Conflicting tie sizes")
        places[cid] = place
    next_rank = 1
    for rank_id, members in sorted(Counter(places.values()).items()):
        if rank_id != next_rank or sizes[rank_id] != members:
            raise ValueError("Inconsistent FFA standings")
        next_rank += members

    ids = list(places)
    differences = dict.fromkeys(ids, 0.0)
    for i, left in enumerate(ids):
        for right in ids[i + 1 :]:
            actual = (
                0.5
                if places[left] == places[right]
                else float(places[left] < places[right])
            )
            difference = actual - expected(ratings[left], ratings[right], scale)
            differences[left] += difference
            differences[right] -= difference
    result = {
        cid: ratings[cid]
        + rounded((factors[cid] if factors else 32) * delta / (count - 1))
        for cid, delta in differences.items()
    }
    if any(not -(2**31) <= value < 2**31 for value in result.values()):
        raise ValueError("Elo rating overflow")
    return result
