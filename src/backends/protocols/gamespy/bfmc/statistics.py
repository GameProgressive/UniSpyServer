"""BFMC comma-separated stats and player rankings."""

from sqlalchemy.orm import Session

from core.settings import runtime_options

from . import data as storage

_KITS = {"assault": 1, "sniper": 2, "specialops": 3, "engineer": 4, "support": 5}
_VEHICLES = {
    "light": "lavd",
    "medium": "mavd",
    "heavy": "havd",
    "helis": "hed",
    "boats": "bod",
}


def namespace() -> int:
    return int(runtime_options.get("UNISPY_BFMC_NAMESPACE_ID", "0"))


def number(value: str | None) -> int | None:
    if not value:
        return None
    value = value.strip()
    return (
        int(value)
        if len(value) <= 10
        and value.isascii()
        and value.isdecimal()
        and int(value) < 2**31
        else None
    )


def player_info(db: Session, params: dict[str, str]) -> str | dict:
    pid = number(params.get("pid"))
    stats = storage.select_bfmc_player_stats(db, {"pid": pid}).mappings().one_or_none()
    return {"stats": dict(stats) if stats else None}


def _expression(params: dict[str, str]):
    import sqlalchemy as sa

    from backends.library.database.protocols.gamespy import (
        GamespyBfmcPlayerStats as stats,
    )

    sort = params.get("sort")
    if sort in ("rank", "score", "pph"):
        return getattr(stats, sort)
    if sort == "vehicles":
        if "v_filter" not in params:
            return stats.lavd + stats.mavd + stats.havd + stats.hed + stats.bod
        field = _VEHICLES.get(params["v_filter"])
        return getattr(stats, field) if field else None
    if sort not in ("kills", "ratio"):
        return None
    kills, deaths = stats.kills, stats.deaths
    if "k_filter" in params:
        kit = _KITS.get(params["k_filter"])
        if kit is None:
            return None
        kills, deaths = getattr(stats, f"k{kit}"), getattr(stats, f"s{kit}")
    if sort == "kills":
        return kills
    return sa.func.coalesce(
        sa.cast(kills, sa.Double) * 100 / sa.func.nullif(deaths, 0), 0
    )


def leaderboard(db: Session, params: dict[str, str]) -> str | dict:
    value = _expression(params)
    if value is None:
        return ""
    ids = [
        pid
        for raw in params.get("pid", "").split(",")
        if (pid := number(raw)) is not None
    ]
    if len(ids) > 1024:
        raise ValueError("Too many players")
    own = ids[0] if ids else None
    around = own if len(ids) == 1 else None
    from backends.library.database.protocols.gamespy import (
        GamespyBfmcPlayerStats as stats,
    )

    order = [value.desc()]
    if params["sort"] == "rank":
        order.extend([stats.score.desc(), stats.pph.desc()])
    rows = storage.with_bfmc_player_stats(
        db,
        order,
        value,
        {"ns": namespace(), "ids": ids, "subset": len(ids) > 1, "around": around},
    )
    return {
        "ranking": {
            "own": own,
            "sort": params["sort"],
            "rows": [
                {
                    k: getattr(row, k)
                    for k in (
                        "rank",
                        "pph",
                        "score",
                        "stat",
                        "nick",
                        "profileid",
                        "place",
                    )
                }
                for row in rows
            ],
        }
    }
