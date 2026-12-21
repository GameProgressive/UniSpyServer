"""Project QR fields into the public directory at heartbeat ingestion."""

import re

from core.contracts.query_report.listing import Listing


def _table(data: dict[str, str], name: str, columns: tuple[str, ...]):
    rows = []
    for i in range(256):
        if label := data.get(name + str(i)):
            rows.append(
                {
                    "name": label,
                    "values": {
                        k: data[k + str(i)] for k in columns if k + str(i) in data
                    },
                }
            )
    return {
        "columns": [k for k in columns if any(k in row["values"] for row in rows)],
        "rows": rows,
    }


def listing(raw: dict[str, str], game_name: str) -> Listing:
    data = {
        k.lower(): str(v)[:256]
        for k, v in raw.items()
        if isinstance(v, (str, int, float))
    }

    def number(field, values=data):
        raw = values.get(field, "")
        return int(raw) if re.fullmatch("[0-9]{1,6}", raw) else None

    server = {
        "name": data.get("hostname") or game_name,
        "map": data.get("mapname"),
        "mode": data.get("gametype"),
        "players": number("numplayers"),
        "maxPlayers": number("maxplayers"),
        "country": data.get("country")
        if re.fullmatch("[a-zA-Z]{2}", data.get("country", ""))
        else None,
        "locked": data.get("password", "0").lower() not in ("0", "false", "no", ""),
    }

    server.update(
        settings=[
            {"key": k, "label": label, "value": data[k]}
            for k, label in (
                ("gamever", "Version"),
                ("gamemode", "Mode"),
                ("timelimit", "Time limit"),
                ("fraglimit", "Frag limit"),
                ("friendlyfire", "Friendly fire"),
                ("dedicated", "Dedicated"),
            )
            if k in data
        ],
        playerList=_table(
            data, "player_", ("score_", "ping_", "team_", "kills_", "deaths_")
        ),
        teamList=_table(data, "team_t", ("score_t",)),
    )

    return Listing.model_validate(server)
