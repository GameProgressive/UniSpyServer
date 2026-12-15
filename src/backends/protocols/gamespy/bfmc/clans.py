"""BFMC clan queries and transactionally authorized membership changes."""

import os

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backends.protocols.gamespy.partner import allows_title
from backends.protocols.gamespy.presence_connection_manager import tickets

from .notifications import notify
from .statistics import namespace, number

_LEADER = 0
_CO_LEADER = 1
_MEMBER = 2
_MEMBER_LIMIT = 256


def leaderboard(db: Session, params: dict[str, str]) -> str:
    around = number(params.get("clanid"))
    if around is None and "clanid" in params:
        return "\r\n"
    start = number(params.get("startrank")) if "endrank" in params else None
    if start == 0 and around is None:
        return "\r\n"
    rows = db.execute(
        text("""
       WITH ranked AS (
         SELECT *, row_number() OVER (
             ORDER BY rating DESC,wins DESC,losses DESC,draws DESC,clanid
         ) AS place FROM gamespy.bfmc_clans
       ), bounds AS (
         SELECT CASE WHEN CAST(:around AS integer) IS NULL THEN :start
            ELSE (SELECT greatest(1,place-4) FROM ranked WHERE clanid=:around)
         END AS first_rank
       )
       SELECT * FROM ranked,bounds WHERE place>=first_rank ORDER BY place LIMIT :size"""),
        {
            "around": around,
            "start": start or 1,
            "size": 10 if around is not None else 7,
        },
    )
    lines = [
        f"{r.clanid},{r.place},{r.tag},{r.name},{r.rating},{r.wins},{r.losses},{r.draws}"
        for r in rows
    ]
    return "OK\r\n" + "\r\n".join(lines) if lines else "\r\n"


def info(db: Session, params: dict[str, str]) -> str:
    name = params.get("name")
    if name and (not name.isascii() or "\x00" in name):
        name = None
    row = db.execute(
        text("""
        SELECT c.*,(SELECT count(*) FROM gamespy.bfmc_clan_members WHERE clanid=c.clanid) AS n
        FROM gamespy.bfmc_clans c
        WHERE c.clanid=:id OR name=:name OR tag=:name
           OR clanid=(SELECT clanid FROM gamespy.bfmc_clan_members WHERE profileid=:pid)
        ORDER BY (c.clanid=:id) DESC,(name=:name OR tag=:name) DESC,clanid LIMIT 1
    """),
        {
            "id": number(params.get("clanid")),
            "name": name,
            "pid": number(params.get("profileid")),
        },
    ).one_or_none()
    if not row:
        return "\r\n"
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


def members(db: Session, params: dict[str, str]) -> str:
    cid = number(params.get("clanid"))
    rows = db.execute(
        text("""
        SELECT profileid,rank FROM gamespy.bfmc_clans LEFT JOIN gamespy.bfmc_clan_members USING(clanid)
        WHERE clanid=:id ORDER BY profileid LIMIT 257"""),
        {"id": cid},
    ).all()
    if not rows:
        return "\r\n"
    if len(rows) > _MEMBER_LIMIT:
        return "ERROR"
    return "OK\r\n" + "\r\n".join(
        f"{r.profileid},{r.rank}" for r in rows if r.profileid is not None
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


def _create(db: Session, actor: int, params: dict[str, str]) -> str:
    fields = _fields(params, False)
    if fields is None:
        return "ERROR"
    clan = db.scalar(
        text("""INSERT INTO gamespy.bfmc_clans(name,tag,homepage,info,region)
                    VALUES(:name,:tag,:homepage,:info,:region)
                    ON CONFLICT DO NOTHING RETURNING clanid"""),
        fields,
    )
    if clan is None:
        return "NAMEINUSE"
    db.execute(
        text(
            "INSERT INTO gamespy.bfmc_clan_members(profileid,clanid,rank) VALUES(:id,:clan,0)"
        ),
        {"id": actor, "clan": clan},
    )
    return "OK"


def _active(db: Session, pid: int) -> bool:
    return bool(
        db.scalar(
            text("""SELECT true FROM gamespy.profiles p JOIN gamespy.users u ON p.user_id=u.id
           WHERE p.id=:pid AND NOT u.banned AND NOT u.deleted
           AND EXISTS(SELECT 1 FROM gamespy.subprofiles s WHERE s.profile_id=p.id AND namespace_id=:ns)"""),
            {"pid": pid, "ns": namespace()},
        )
    )


def _mutate(db: Session, cmd: str, params: dict[str, str], actor: int) -> str:
    target = number(params.get("profileid"))
    # Lock the affected identities in one order, then recheck permissions
    # under the clan lock. The unique member constraint also covers races.
    for pid in sorted({actor, target or actor}):
        db.execute(
            text("SELECT pg_advisory_xact_lock(hashtext('gamespy.bfmc'),:id)"),
            {"id": pid},
        )
    cid = db.scalar(
        text("SELECT clanid FROM gamespy.bfmc_clan_members WHERE profileid=:id"),
        {"id": actor},
    )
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
    if not db.scalar(
        text("SELECT clanid FROM gamespy.bfmc_clans WHERE clanid=:id FOR UPDATE"),
        {"id": cid},
    ):
        return "INVALIDCLAN"
    ranks = {
        row.profileid: row.rank
        for row in db.execute(
            text("""SELECT profileid,rank
         FROM gamespy.bfmc_clan_members WHERE clanid=:id LIMIT 257"""),
            {"id": cid},
        )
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
            db.execute(
                text("DELETE FROM gamespy.bfmc_clans WHERE clanid=:id"), {"id": cid}
            )
        else:
            fields = _fields(params, True)
            if fields is None:
                return "ERROR"
            db.execute(
                text("""UPDATE gamespy.bfmc_clans SET tag=coalesce(:tag,tag),homepage=coalesce(:homepage,homepage),
                       info=coalesce(:info,info),region=coalesce(:region,region) WHERE clanid=:id"""),
                fields | {"id": cid},
            )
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
            db.scalar(
                text("""INSERT INTO gamespy.bfmc_clan_members(clanid,profileid)
             VALUES(:clan,:target) ON CONFLICT DO NOTHING RETURNING profileid"""),
                {"clan": cid, "target": target},
            )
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
            db.execute(
                text(
                    "UPDATE gamespy.bfmc_clan_members SET rank=1 WHERE clanid=:id AND profileid=:pid"
                ),
                {"id": cid, "pid": actor},
            )
        db.execute(
            text(
                "UPDATE gamespy.bfmc_clan_members SET rank=:rank WHERE clanid=:id AND profileid=:pid"
            ),
            {"rank": new, "id": cid, "pid": target},
        )
    elif cmd == "deletemember":
        if rank >= ranks[target] and not (actor == target and rank != _LEADER):
            return "NOTLEADER"
        db.execute(
            text(
                "DELETE FROM gamespy.bfmc_clan_members WHERE clanid=:id AND profileid=:pid"
            ),
            {"id": cid, "pid": target},
        )
    else:
        return "ERROR"
    if target != actor:
        notify(db, actor, [target], "BFMCC-UPDATE\t")
        if cmd == "deletemember":
            notify(db, actor, [target], "You have been removed from the clan.")
    return "OK"


def mutate(db: Session, cmd: str, params: dict[str, str]) -> str:
    actor = tickets.resolve(params.get("authtoken", "").strip())
    if (
        not actor
        or not _active(db, actor)
        or not allows_title(db, actor, os.getenv("UNISPY_BFMC_GAMENAME", "bf2mc"))
    ):
        return "CANTJOIN" if cmd == "createclan" else "INVALIDCLAN"
    try:
        with db.begin_nested():
            return _mutate(db, cmd, params, actor)
    except IntegrityError:
        return "ERROR"
