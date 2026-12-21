"""BFMC stats and player rankings."""

from sqlalchemy.orm import Session

from core.contracts.gamespy.bfmc_requests import RankingQuery
from core.settings import runtime_options

from . import data as storage

_VEHICLES = {
    "light": "lavd",
    "medium": "mavd",
    "heavy": "havd",
    "helicopter": "hed",
    "boat": "bod",
}


def namespace() -> int:
    return int(runtime_options.get("UNISPY_BFMC_NAMESPACE_ID", "0"))


def player_info(db: Session, params: dict) -> str | dict:
    pid = params.get("pid")
    stats = storage.select_bfmc_player_stats(db, {"pid": pid}).mappings().one_or_none()
    return {"stats": dict(stats) if stats else None}


def _expression(query: RankingQuery):
    import sqlalchemy as sa

    from backends.library.database.protocols.gamespy import (
        GamespyBfmcPlayerStats as stats,
    )

    sort = query.metric
    if sort == "points_per_hour":
        return stats.pph
    if sort in ("rank", "score"):
        return getattr(stats, sort)
    if sort == "vehicles":
        if query.vehicle is None:
            return stats.lavd + stats.mavd + stats.havd + stats.hed + stats.bod
        return getattr(stats, _VEHICLES[query.vehicle])
    kills, deaths = stats.kills, stats.deaths
    if query.kit is not None:
        kills, deaths = getattr(stats, f"k{query.kit}"), getattr(stats, f"s{query.kit}")
    if sort == "kills":
        return kills
    return sa.func.coalesce(
        sa.cast(kills, sa.Double) * 100 / sa.func.nullif(deaths, 0), 0
    )


def leaderboard(db: Session, query: RankingQuery | None) -> str | dict:
    if query is None:
        return "no_results"
    value = _expression(query)
    ids = query.player_ids
    own = ids[0] if ids else None
    around = own if len(ids) == 1 else None
    from backends.library.database.protocols.gamespy import (
        GamespyBfmcPlayerStats as stats,
    )

    order = [value.desc()]
    if query.metric == "rank":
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
            "metric": query.metric,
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
