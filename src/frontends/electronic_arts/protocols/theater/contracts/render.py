from types import SimpleNamespace

from core.contracts.electronic_arts.commands import Reply
from frontends.electronic_arts.library.frames import message


def render(frame, result):
    if result.game is not None:
        game = SimpleNamespace(
            gid=result.game["gid"], fields=result.game["fields"], owner=result.owner
        )
        if frame.kind == "GDAT":
            return _reply(frame, **{**game.fields, "GID": game.gid})
        if result.player is not None:
            return _enter(game, frame, result.player["PID"], result.player)
        return _created(frame, game, game.fields)
    if result.values is not None:
        values = result.values
        if frame.kind == "ECHO":
            return _reply(
                frame,
                UGID=frame.fields.get("UGID", ""),
                TYPE=1,
                ERR=0,
                UID=frame.fields.get("UID", ""),
                IP=values["ip"],
                PORT=values["port"],
            )
        if frame.kind == "USER":
            return _reply(
                frame,
                CID=frame.fields.get("CID", ""),
                NAME=frame.fields.get("NAME", ""),
            )
        if frame.kind == "CONN":
            import time

            return _reply(
                frame,
                TIME=int(time.time()),
                activityTimeoutSecs=values["timeout"],
                PROT=frame.fields.get("PROT", "2"),
            )
        if "player_id" in values:
            return _reply(frame, PID=values["player_id"])
        return _reply(frame, **values)
    return result


def _created(frame, game, data):
    join = data.get("JOIN", "O")
    return Reply(
        frames=[
            message(
                "CGAM",
                frame.identifier,
                {
                    "TID": frame.tid,
                    "LID": "1",
                    "GID": game.gid,
                    "UGID": data.get("UGID", ""),
                    "MAX-PLAYERS": data.get("MAX-PLAYERS", "0"),
                    "EKEY": data["EKEY"],
                    "SECRET": data["SECRET"],
                    "JOIN": join,
                    "J": join,
                },
            )
        ]
    )


def _enter(game, frame, pid: str, player: dict[str, str]) -> Reply:
    lobby = player.get("LID", "1")
    info = game.fields
    pl = info.get("PL", "PC")
    ip = info["IP"]
    port = info.get("PORT", "0")
    first = message(
        "EGAM", frame.identifier, {"TID": frame.tid, "LID": lobby, "GID": game.gid}
    )
    second = message(
        "EGEG",
        frame.identifier,
        {
            "TID": frame.tid,
            "PL": pl,
            "TICKET": 0,
            "PID": pid,
            "I": ip,
            "P": port,
            "HUID": 1,
            "EKEY": info["EKEY"],
            "INT-IP": info.get("INT-IP", ip),
            "INT-PORT": info.get("INT-PORT", port),
            "SECRET": info["SECRET"],
            "UGID": info.get("UGID", ""),
            "LID": lobby,
            "GID": game.gid,
        },
    )
    player.update(TID=frame.tid, LID=lobby, PL=pl)
    player.setdefault("TICKET", "0")
    player.setdefault("PTYPE", "P")
    for key in ("NAME", "UID", "R-USER", "R-UID", "R-U-accid"):
        player.setdefault(key, pid)
    for key in ("IP", "PORT"):
        player["INT-" + key] = player.setdefault("R-INT-" + key, player[key])
    notify = message("EGRQ", frame.identifier, player)
    return Reply(
        frames=[first, second],
        notifications={game.owner: notify},
    )


def _reply(frame, **fields) -> Reply:
    return Reply(
        frames=[message(frame.kind, frame.identifier, {"TID": frame.tid, **fields})]
    )
