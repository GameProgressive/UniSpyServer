from types import SimpleNamespace


def leaderboard(rows):
    rows = [SimpleNamespace(**row) for row in rows]
    lines = [
        f"{r.clanid},{r.place},{r.tag},{r.name},{r.rating},{r.wins},{r.losses},{r.draws}"
        for r in rows
    ]
    return "OK\r\n" + "\r\n".join(lines) if lines else "\r\n"


def info(data):
    row = SimpleNamespace(**data)
    return "\r\n".join(
        (
            "OK",
            f"clanID,{row.clanid}",
            f"name,{row.name}",
            f"tag,{row.tag}",
            f"homepage,{row.homepage}",
            f"info,{row.info}",
            f"region,{row.region}",
            "lastreportdate,69_1337_69",
            f"rating,{row.rating}",
            f"wins,{row.wins}",
            f"losses,{row.losses}",
            f"draws,{row.draws}",
            f"membercount,{row.n}",
        )
    )


def members(rows):
    rows = [SimpleNamespace(**row) for row in rows]
    return "OK\r\n" + "\r\n".join(
        f"{r.profileid},{r.rank}" for r in rows if r.profileid is not None
    )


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


def player_info(stats):
    return ",".join(str(stats[f] if stats else int(f == "rank")) for f in _FIELDS)


def ranking(data):
    params = data
    own = data["own"]
    rows = [SimpleNamespace(**row) for row in data["rows"]]
    lines = []
    for row in rows:
        if params["sort"] == "rank":
            result = f"{row.rank},{row.pph},{row.score}"
        elif params["sort"] == "ratio":
            result = f"{row.stat:.6f}"
        else:
            result = str(row.stat)
        nick = "".join("_" if ch in ",\r\n" else ch for ch in row.nick)
        marker = "-" if row.profileid == own else ""
        lines.append(f"{marker}{row.place},{nick},{result}")
    return "\r\n".join(lines)


_OUTCOMES = {
    "failed": "ERROR",
    "name_taken": "NAMEINUSE",
    "already_joined": "CANTJOIN",
    "leader_required": "NOTLEADER",
    "invalid_clan": "INVALIDCLAN",
    "ok": "OK",
    "no_results": "",
}


def encode(data):
    if "empty" in data:
        return "\r\n"
    for key, fn in {
        "members": members,
        "info": info,
        "leaderboard": leaderboard,
        "stats": player_info,
        "ranking": ranking,
    }.items():
        if key in data:
            return fn(data[key])
    return _OUTCOMES[data["outcome"]]
