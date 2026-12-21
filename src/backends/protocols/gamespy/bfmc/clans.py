"""BFMC clan queries and transactionally authorized membership changes."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backends.protocols.gamespy.partner import allows_title
from backends.protocols.gamespy.presence_connection_manager import tickets
from core.settings import runtime_options

from . import data as storage
from .notifications import notify
from .statistics import namespace, number

_LEADER = 0
_CO_LEADER = 1
_MEMBER = 2
_MEMBER_LIMIT = 256


def leaderboard(db: Session, params: dict[str, str]) -> str | dict:
    around = number(params.get("clanid"))
    if around is None and "clanid" in params:
        return {"empty": True}
    start = number(params.get("startrank")) if "endrank" in params else None
    if start == 0 and around is None:
        return {"empty": True}
    rows = storage.with_bfmc_clans(
        db,
        {
            "around": around,
            "start": start or 1,
            "size": 10 if around is not None else 7,
        },
    )
    return {
        "leaderboard": [
            {
                k: getattr(r, k)
                for k in (
                    "clanid",
                    "place",
                    "tag",
                    "name",
                    "rating",
                    "wins",
                    "losses",
                    "draws",
                )
            }
            for r in rows
        ]
    }


def info(db: Session, params: dict[str, str]) -> str | dict:
    name = params.get("name")
    if name and (not name.isascii() or "\x00" in name):
        name = None
    row = storage.select_bfmc_clan_members(
        db,
        {
            "id": number(params.get("clanid")),
            "name": name,
            "pid": number(params.get("profileid")),
        },
    ).one_or_none()
    if not row:
        return {"empty": True}
    return {
        "info": {
            k: getattr(row, k)
            for k in (
                "clanid",
                "name",
                "tag",
                "homepage",
                "info",
                "region",
                "rating",
                "wins",
                "losses",
                "draws",
                "n",
            )
        }
    }


def members(db: Session, params: dict[str, str]) -> str | dict:
    cid = number(params.get("clanid"))
    rows = storage.select_bfmc_clans(db, {"id": cid}).all()
    if not rows:
        return {"empty": True}
    if len(rows) > _MEMBER_LIMIT:
        return "ERROR"
    return {"members": [dict(profileid=r.profileid, rank=r.rank) for r in rows]}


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


def _create(db: Session, actor: int, params: dict[str, str]) -> str:
    fields = _fields(params, False)
    if fields is None:
        return "ERROR"
    clan = storage.insert_bfmc_clans(db, fields)
    if clan is None:
        return "NAMEINUSE"
    storage.insert_bfmc_clan_members(db, {"id": actor, "clan": clan})
    return "OK"


def _active(db: Session, pid: int) -> bool:
    return bool(storage.select_profiles(db, {"pid": pid, "ns": namespace()}))


def _mutate(db: Session, cmd: str, params: dict[str, str], actor: int) -> str:
    target = number(params.get("profileid"))
    # Lock the affected identities in one order, then recheck permissions
    # under the clan lock. The unique member constraint also covers races.
    for pid in sorted({actor, target or actor}):
        storage.select_mutate(db, {"id": pid})
    cid = storage.select_bfmc_clan_members_mutate(db, {"id": actor})
    if cmd == "createclan":
        return "CANTJOIN" if cid else _create(db, actor, params)
    if cmd == "clanmessage":
        message = params.get("message")
        if (
            message is None
            or not message.isascii()
            or len(message) > 4096
            or "\\" in message
            or "\0" in message
        ):
            return "ERROR"
        if not cid:
            return "OK"
    if not cid:
        return "NOTLEADER" if cmd == "addmember" else "INVALIDCLAN"
    if not storage.select_bfmc_clans_mutate(db, {"id": cid}):
        return "INVALIDCLAN"
    ranks = {
        row.profileid: row.rank
        for row in storage.select_bfmc_clan_members_2(db, {"id": cid})
    }
    if actor not in ranks or len(ranks) > _MEMBER_LIMIT:
        return "ERROR"
    rank = ranks[actor]
    if cmd == "clanmessage":
        notify(
            db,
            actor,
            [pid for pid in ranks if pid != actor],
            "Clan message: " + params["message"],
        )
        return "OK"
    if cmd in ("disband", "updateclan"):
        if rank != _LEADER:
            return "NOTLEADER"
        if cmd == "disband":
            storage.delete_bfmc_clans(db, {"id": cid})
        else:
            fields = _fields(params, True)
            if fields is None:
                return "ERROR"
            storage.update_bfmc_clans(db, fields | {"id": cid})
        return "OK"
    if cmd == "addmember" and rank > _CO_LEADER:
        return "NOTLEADER"
    if not target:
        return "ERROR"
    if cmd == "addmember":
        if len(ranks) >= _MEMBER_LIMIT or not _active(db, target):
            return "ERROR"
        if target in ranks:
            return "OK"
        # A leader cannot move members out of another clan unilaterally.
        if (
            storage.insert_bfmc_clan_members_mutate(db, {"clan": cid, "target": target})
            is None
        ):
            return "ERROR"
    elif target not in ranks:
        return "ERROR"
    elif cmd == "changerank":
        new = number(params.get("rank"))
        if new is None or new > _MEMBER or (actor == target and new != _LEADER):
            return "ERROR"
        if rank != _LEADER:
            return "NOTLEADER"
        if new == _LEADER:
            storage.update_bfmc_clan_members_mutate(db, {"id": cid, "pid": actor})
        storage.update_bfmc_clan_members(db, {"rank": new, "id": cid, "pid": target})
    elif cmd == "deletemember":
        if rank >= ranks[target] and not (actor == target and rank != _LEADER):
            return "NOTLEADER"
        storage.delete_bfmc_clan_members(db, {"id": cid, "pid": target})
    else:
        return "ERROR"
    if target != actor:
        notify(db, actor, [target], "BFMCC-UPDATE\t")
        if cmd == "deletemember":
            notify(db, actor, [target], "You have been removed from the clan.")
    return "OK"


def mutate(db: Session, cmd: str, params: dict[str, str]) -> str:
    actor = tickets.resolve(params.get("authtoken", "").strip(), db)
    if (
        not actor
        or not _active(db, actor)
        or not allows_title(
            db, actor, runtime_options.get("UNISPY_BFMC_GAMENAME", "bf2mc")
        )
    ):
        return "CANTJOIN" if cmd == "createclan" else "INVALIDCLAN"
    try:
        with db.begin_nested():
            return _mutate(db, cmd, params, actor)
    except IntegrityError:
        return "ERROR"
