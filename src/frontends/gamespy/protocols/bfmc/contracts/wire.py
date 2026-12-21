from urllib.parse import parse_qsl

from core.contracts.gamespy.bfmc_requests import ClanCommand, RankingQuery
from frontends.gamespy.library.gp_tickets import ticket_or_empty
from core.contracts.gateway import Response
from frontends.gamespy.library.clan_messages import valid_message

_READ = {
    "/BFMC/Stats/getplayerinfo.aspx": "statistics.player_info",
    "/BFMC/Stats/stats.aspx": "statistics.leaderboard",
    "/BFMC/Clans/leaderboard.aspx": "clans.leaderboard",
    "/BFMC/Clans/claninfo.aspx": "clans.info",
    "/BFMC/Clans/clanmembers.aspx": "clans.members",
}
_WRITE = {
    f"/BFMC/Clans/{cmd}.aspx": cmd
    for cmd in (
        "createclan",
        "updateclan",
        "disband",
        "changerank",
        "addmember",
        "deletemember",
        "clanmessage",
    )
}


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


def _fields(params: dict[str, str], update: bool) -> dict[str, str | int | None] | None:
    limits = {"homepage": 256, "info": 1024}
    if not update:
        limits["name"] = 32
    fields: dict[str, str | int | None] = dict.fromkeys(
        ("tag", "homepage", "info", "region")
    )
    if not update:
        fields.update(name="", tag="", homepage="", info="", region=1)
    for key, value in params.items():
        if key == "authtoken":
            continue
        if not value.isascii() or any(ch in value for ch in ",\r\n\0"):
            return None
        if key in limits:
            limit = limits[key]
            fields[key] = value[: limit - 1] if len(value) > limit else value
        elif key == "tag" and 2 <= len(value) <= 3:
            fields[key] = value
        elif key == "region" and number(value) in (1, 2, 3):
            fields[key] = int(value)
        else:
            return None
    return fields


_METRICS = {
    "rank": "rank",
    "score": "score",
    "pph": "points_per_hour",
    "vehicles": "vehicles",
    "kills": "kills",
    "ratio": "kill_ratio",
}
_KITS = {"assault": 1, "sniper": 2, "specialops": 3, "engineer": 4, "support": 5}
_VEHICLES = {
    "light": "light",
    "medium": "medium",
    "heavy": "heavy",
    "helis": "helicopter",
    "boats": "boat",
}


def _ranking(params: dict[str, str]) -> RankingQuery | None:
    metric = _METRICS.get(params.get("sort", ""))
    if metric is None:
        return None
    kit = vehicle = None
    if metric in ("kills", "kill_ratio") and "k_filter" in params:
        kit = _KITS.get(params["k_filter"])
        if kit is None:
            return None
    if metric == "vehicles" and "v_filter" in params:
        vehicle = _VEHICLES.get(params["v_filter"])
        if vehicle is None:
            return None
    ids = [
        pid
        for raw in params.get("pid", "").split(",")
        if (pid := number(raw)) is not None
    ]
    return RankingQuery.model_validate(
        dict(metric=metric, kit=kit, vehicle=vehicle, player_ids=ids)
    )


def exchange(name, request, call):
    if request.method not in ("GET", "POST", "HEAD"):
        return Response(status=405)
    op = _READ.get(request.path) or _WRITE.get(request.path)
    if not op:
        return Response(status=404)
    if request.method == "HEAD" and request.path in _WRITE:
        return Response(status=405)
    ranking = None
    try:
        params = dict(
            parse_qsl(
                request.query,
                keep_blank_values=True,
                errors="strict",
                max_num_fields=32,
            )
        )
        if op in _WRITE.values():
            params["authtoken"] = ticket_or_empty(params.get("authtoken", "").strip())
        if op == "clanmessage" and not valid_message(params.get("message", "")):
            params.pop("message", None)
        if (
            op == "clans.info"
            and (name := params.get("name"))
            and (not name.isascii() or "\x00" in name)
        ):
            params.pop("name")
        if op in ("createclan", "updateclan"):
            params = {
                "authtoken": params.get("authtoken", ""),
                "changes": _fields(params, op == "updateclan"),
            }
        elif op == "statistics.leaderboard":
            ranking = _ranking(params)
            params = {}
        else:
            for key in ("clanid", "startrank", "profileid", "pid", "rank"):
                if key in params:
                    params[key] = number(params[key])
    except ValueError:
        params = None
    result = call(
        request.model_copy(update={"query": "", "body": b""}),
        ClanCommand(action=op, params=params, ranking=ranking),
    )
    if result.status == 200:
        result.headers = {"content-type": "text/plain", "cache-control": "no-store"}
    return result
