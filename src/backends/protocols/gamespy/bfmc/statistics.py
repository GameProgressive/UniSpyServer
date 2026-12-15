"""BFMC comma-separated stats and player rankings."""

import os

from sqlalchemy import text
from sqlalchemy.orm import Session

_FIELDS = [
    "score",
    "rank",
    "pph",
    "kills",
    "suicides",
    "time",
    "lavd",
    "mavd",
    "havd",
    "hed",
    "pld",
    "bod",
    "k1",
    "s1",
    "k2",
    "s2",
    "k3",
    "s3",
    "k4",
    "s4",
    "k5",
    "s5",
    "tk",
    "medals",
    "ttb",
    "mv",
    "ngp",
]
_KITS = {"assault": 1, "sniper": 2, "specialops": 3, "engineer": 4, "support": 5}
_VEHICLES = {
    "light": "lavd",
    "medium": "mavd",
    "heavy": "havd",
    "helis": "hed",
    "boats": "bod",
}


def namespace() -> int:
    return int(os.getenv("UNISPY_BFMC_NAMESPACE_ID", "0"))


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


def player_info(db: Session, params: dict[str, str]) -> str:
    pid = number(params.get("pid"))
    stats = (
        db.execute(
            text("SELECT * FROM gamespy.bfmc_player_stats WHERE profileid=:pid"),
            {"pid": pid},
        )
        .mappings()
        .one_or_none()
    )
    return ",".join(str(stats[f] if stats else int(f == "rank")) for f in _FIELDS)


def _expression(params: dict[str, str]) -> str | None:
    # Only return SQL expressions assembled from constant field names.
    sort = params.get("sort")
    if sort in ("rank", "score", "pph"):
        return sort
    if sort == "vehicles":
        return (
            _VEHICLES.get(params["v_filter"])
            if "v_filter" in params
            else "lavd+mavd+havd+hed+bod"
        )
    if sort not in ("kills", "ratio"):
        return None
    kills, deaths = "kills", "deaths"
    if "k_filter" in params:
        kit = _KITS.get(params["k_filter"])
        if kit is None:
            return None
        kills, deaths = f"k{kit}", f"s{kit}"
    if sort == "kills":
        return kills
    return f"coalesce({kills}::double precision*100/nullif({deaths},0),0)"


def leaderboard(db: Session, params: dict[str, str]) -> str:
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
    order = "rank DESC,score DESC,pph DESC" if value == "rank" else f"{value} DESC"
    rows = db.execute(
        text(f"""
        WITH ranked AS (
            SELECT profileid,nick,rank,pph,score,({value}) AS stat,
              row_number() OVER (ORDER BY {order},profileid) AS place
            FROM gamespy.bfmc_player_stats
            JOIN LATERAL (
                SELECT unique_nick AS nick FROM gamespy.subprofiles
                WHERE profile_id=profileid AND namespace_id=:ns AND unique_nick IS NOT NULL
                ORDER BY id LIMIT 1
            ) AS names ON true
            WHERE NOT :subset OR profileid=ANY(CAST(:ids AS integer[]))
        ), bounds AS (
            SELECT CASE WHEN CAST(:around AS integer) IS NULL THEN 1
                ELSE (SELECT greatest(1,place-4) FROM ranked WHERE profileid=:around)
                END AS first_rank
        )
        SELECT ranked.* FROM ranked,bounds WHERE place>=first_rank ORDER BY place LIMIT 10"""),
        {"ns": namespace(), "ids": ids, "subset": len(ids) > 1, "around": around},
    )
    lines = []
    for row in rows:
        if value == "rank":
            result = f"{row.rank},{row.pph},{row.score}"
        elif params["sort"] == "ratio":
            result = f"{row.stat:.6f}"
        else:
            result = str(row.stat)
        nick = "".join("_" if ch in ",\r\n" else ch for ch in row.nick)
        marker = "-" if row.profileid == own else ""
        lines.append(f"{marker}{row.place},{nick},{result}")
    return "\r\n".join(lines)
