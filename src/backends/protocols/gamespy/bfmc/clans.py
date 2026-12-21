"""BFMC clan queries and transactionally authorized membership changes."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backends.protocols.gamespy.partner import allows_title
from backends.protocols.gamespy.presence_connection_manager import tickets
from core.settings import runtime_options

from . import data as storage
from .notifications import notify
from .statistics import namespace

_LEADER = 0
_CO_LEADER = 1
_MEMBER = 2
_MEMBER_LIMIT = 256


def leaderboard(db: Session, params: dict) -> str | dict:
    around = params.get("clanid")
    if around is None and "clanid" in params:
        return {"empty": True}
    start = params.get("startrank") if "endrank" in params else None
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


def info(db: Session, params: dict) -> str | dict:
    name = params.get("name")
    row = storage.select_bfmc_clan_members(
        db,
        {
            "id": params.get("clanid"),
            "name": name,
            "pid": params.get("profileid"),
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


def members(db: Session, params: dict) -> str | dict:
    cid = params.get("clanid")
    rows = storage.select_bfmc_clans(db, {"id": cid}).all()
    if not rows:
        return {"empty": True}
    if len(rows) > _MEMBER_LIMIT:
        return "failed"
    return {"members": [dict(profileid=r.profileid, rank=r.rank) for r in rows]}


def _create(db: Session, actor: int, params: dict) -> str:
    fields = params.get("changes")
    if fields is None:
        return "failed"
    clan = storage.insert_bfmc_clans(db, fields)
    if clan is None:
        return "name_taken"
    storage.insert_bfmc_clan_members(db, {"id": actor, "clan": clan})
    return "ok"


def _active(db: Session, pid: int) -> bool:
    return bool(storage.select_profiles(db, {"pid": pid, "ns": namespace()}))


def _mutate(db: Session, cmd: str, params: dict, actor: int) -> str:
    target = params.get("profileid")
    # Lock the affected identities in one order, then recheck permissions
    # under the clan lock. The unique member constraint also covers races.
    for pid in sorted({actor, target or actor}):
        storage.select_mutate(db, {"id": pid})
    cid = storage.select_bfmc_clan_members_mutate(db, {"id": actor})
    if cmd == "createclan":
        return "already_joined" if cid else _create(db, actor, params)
    if cmd == "clanmessage":
        message = params.get("message")
        if not isinstance(message, str) or len(message) > 4096:
            return "failed"
        if not cid:
            return "ok"
    if not cid:
        return "leader_required" if cmd == "addmember" else "invalid_clan"
    if not storage.select_bfmc_clans_mutate(db, {"id": cid}):
        return "invalid_clan"
    ranks = {
        row.profileid: row.rank
        for row in storage.select_bfmc_clan_members_2(db, {"id": cid})
    }
    if actor not in ranks or len(ranks) > _MEMBER_LIMIT:
        return "failed"
    rank = ranks[actor]
    if cmd == "clanmessage":
        notify(
            db,
            actor,
            [pid for pid in ranks if pid != actor],
            "message",
            params["message"],
        )
        return "ok"
    if cmd in ("disband", "updateclan"):
        if rank != _LEADER:
            return "leader_required"
        if cmd == "disband":
            storage.delete_bfmc_clans(db, {"id": cid})
        else:
            fields = params.get("changes")
            if fields is None:
                return "failed"
            storage.update_bfmc_clans(db, fields | {"id": cid})
        return "ok"
    if cmd == "addmember" and rank > _CO_LEADER:
        return "leader_required"
    if not target:
        return "failed"
    if cmd == "addmember":
        if len(ranks) >= _MEMBER_LIMIT or not _active(db, target):
            return "failed"
        if target in ranks:
            return "ok"
        # A leader cannot move members out of another clan unilaterally.
        if (
            storage.insert_bfmc_clan_members_mutate(db, {"clan": cid, "target": target})
            is None
        ):
            return "failed"
    elif target not in ranks:
        return "failed"
    elif cmd == "changerank":
        new = params.get("rank")
        if new is None or new > _MEMBER or (actor == target and new != _LEADER):
            return "failed"
        if rank != _LEADER:
            return "leader_required"
        if new == _LEADER:
            storage.update_bfmc_clan_members_mutate(db, {"id": cid, "pid": actor})
        storage.update_bfmc_clan_members(db, {"rank": new, "id": cid, "pid": target})
    elif cmd == "deletemember":
        if rank >= ranks[target] and not (actor == target and rank != _LEADER):
            return "leader_required"
        storage.delete_bfmc_clan_members(db, {"id": cid, "pid": target})
    else:
        return "failed"
    if target != actor:
        notify(db, actor, [target], "membership_changed")
        if cmd == "deletemember":
            notify(db, actor, [target], "removed")
    return "ok"


def mutate(db: Session, cmd: str, params: dict) -> str:
    actor = tickets.resolve(params.get("authtoken", "").strip(), db)
    if (
        not actor
        or not _active(db, actor)
        or not allows_title(
            db, actor, runtime_options.get("UNISPY_BFMC_GAMENAME", "bf2mc")
        )
    ):
        return "already_joined" if cmd == "createclan" else "invalid_clan"
    try:
        with db.begin_nested():
            return _mutate(db, cmd, params, actor)
    except IntegrityError:
        return "failed"
