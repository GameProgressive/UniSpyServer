"""App-scoped MLS game discovery, admission and server reports."""

import hashlib
import hmac
import secrets
from struct import pack, unpack_from

from sqlalchemy import text
from sqlalchemy.orm import Session

from backends.protocols.sce.medius import Channel
from core.contracts.sce.medius import cstr, fixed
from core.contracts.sce.mls import net_info, reply

DENIED = -985
FULL = -948
PASSWORD = -978


def _password(raw: bytes, salt: bytes) -> str:
    return (salt + hashlib.pbkdf2_hmac("sha256", raw, salt, 100000)).hex()


def create(db: Session, channel: Channel, payload: bytes) -> bytes:
    app, minimum, maximum, level, name, password, _, skill, rules, g1, g2, g3, host = (
        unpack_from("<4i64s32s32s6i", payload, 42)
    )
    attrs = unpack_from("<i", payload, 210)[0] if len(payload) >= 214 else 0
    if maximum <= 0 or not cstr(name):
        return reply(payload, 0x1E01, -966, bytes(4))
    if app > 0 and app != channel.app_id:
        return reply(payload, 0x1E01, DENIED, bytes(4))
    raw = password.partition(b"\0")[0]
    args = {
        "app": channel.app_id,
        "owner": channel.account_id,
        "name": cstr(name),
        "minimum": minimum,
        "maximum": maximum,
        "level": level,
        "skill": skill,
        "rules": rules,
        "g1": g1,
        "g2": g2,
        "g3": g3,
        "host": host,
        "attrs": attrs,
        "password": _password(raw, secrets.token_bytes(16)) if raw else "",
    }
    # Check all three quotas under one transaction-scoped lock.
    db.execute(text("SELECT pg_advisory_xact_lock(10078, 1)"))
    world = db.scalar(
        text("""
        INSERT INTO sce.mls_game_worlds
        (app_id,name,host_accountid,min_players,max_players,game_level,
         player_skill_level,rules_set,gen_field1,gen_field2,gen_field3,
         game_host_type,attributes,game_password)
        SELECT :app,:name,:owner,:minimum,:maximum,:level,:skill,:rules,:g1,:g2,:g3,
               :host,:attrs,:password
        WHERE (SELECT count(*) FROM sce.mls_game_worlds)<4096
          AND (SELECT count(*) FROM sce.mls_game_worlds WHERE app_id=:app)<128
          AND (SELECT count(*) FROM sce.mls_game_worlds WHERE host_accountid=:owner)<16
        RETURNING world_id
    """),
        args,
    )
    return reply(payload, 0x1E01, 0 if world else -988, pack("<i", world or 0))


def leave(db: Session, account: int) -> None:
    # Lock the parent before removing membership, as in join() and report().
    db.execute(
        text("""SELECT w.world_id FROM sce.mls_game_worlds w
        JOIN sce.mls_game_world_players p ON p.world_id=w.world_id
        WHERE p.accountid=:account FOR UPDATE OF w"""),
        {"account": account},
    )
    old = db.scalar(
        text(
            "DELETE FROM sce.mls_game_world_players WHERE accountid=:account RETURNING world_id"
        ),
        {"account": account},
    )
    if old:
        db.execute(
            text(
                "UPDATE sce.mls_game_worlds SET player_count=(SELECT count(*) FROM sce.mls_game_world_players WHERE world_id=:old) WHERE world_id=:old"
            ),
            {"old": old},
        )


def join(db: Session, channel: Channel, payload: bytes) -> bytes:
    world, _, password, _ = unpack_from("<ii32si", payload, 42)
    account = channel.account_id
    if account is None:
        return reply(payload, 0x2401, DENIED, bytes(160))
    args = {"app": channel.app_id, "world": world, "account": account}
    # Lock both worlds in stable order when users swap between full games.
    rows = db.execute(
        text("""
        SELECT world_id,status,game_password,max_players FROM sce.mls_game_worlds
        WHERE app_id=:app AND (world_id=:world OR world_id=(
          SELECT world_id FROM sce.mls_game_world_players WHERE accountid=:account))
        ORDER BY world_id FOR UPDATE
    """),
        args,
    )
    game = next((row for row in rows if row.world_id == world), None)
    if not game:
        return reply(payload, 0x2401, DENIED, bytes(160))
    players = db.execute(
        text(
            "SELECT count(*),bool_or(accountid=:account) FROM sce.mls_game_world_players WHERE world_id=:world"
        ),
        args,
    ).one()
    if not players[1]:
        if game.status != 1:
            return reply(payload, 0x2401, DENIED, bytes(160))
        if game.game_password:
            salt = bytes.fromhex(game.game_password[:32])
            if not hmac.compare_digest(
                game.game_password, _password(password.partition(b"\0")[0], salt)
            ):
                return reply(payload, 0x2401, PASSWORD, bytes(160))
        if players[0] >= game.max_players:
            return reply(payload, 0x2401, FULL, bytes(160))
        leave(db, account)
        db.execute(
            text(
                "INSERT INTO sce.mls_game_world_players(world_id,accountid) VALUES(:world,:account)"
            ),
            args,
        )
        db.execute(
            text(
                "UPDATE sce.mls_game_worlds SET player_count=:count WHERE world_id=:world"
            ),
            {**args, "count": players[0] + 1},
        )
    info = net_info("MLS", world, channel.session_key, channel.access_key, game=True)
    return reply(payload, 0x2401, 0, pack("<i", 4) + info)


def report(db: Session, channel: Channel, payload: bytes) -> None:
    if len(payload) < 386 or cstr(payload[2:19]) != channel.session_key:
        return
    world, count = unpack_from("<ii", payload, 22)
    status = unpack_from("<i", payload, 382)[0]
    if count < 0 or status not in (1, 2, 3):
        return
    args = {
        "world": world,
        "app": channel.app_id,
        "account": channel.account_id,
        "count": count,
        "status": status,
    }
    changed = db.scalar(
        text("""
        UPDATE sce.mls_game_worlds SET status=:status,player_count=:count
        WHERE world_id=:world AND app_id=:app AND host_accountid=:account AND status<>3
        RETURNING world_id
    """),
        args,
    )
    if changed and status == 3:
        db.execute(text("DELETE FROM sce.dme_clients WHERE world_id=:world"), args)
        db.execute(
            text("DELETE FROM sce.mls_game_world_players WHERE world_id=:world"), args
        )


def listing(
    db: Session, channel: Channel, payload: bytes, extended: bool
) -> list[bytes]:
    if extended:
        code, width = 0xEB01, 372
        page, size = 1, 128
    else:
        code, width = 0x2A01, 84
        page, size = unpack_from("<HH", payload, 46)
        if page < 1 or not 1 <= size <= 128:
            return [reply(payload, code, DENIED, bytes(width - 4) + pack("<i", 1))]
    games = db.execute(
        text("""
        SELECT * FROM sce.mls_game_worlds WHERE app_id=:app
        AND (NOT :extended OR status IN (1,2))
        ORDER BY world_id LIMIT :size OFFSET :offset
    """),
        {
            "app": channel.app_id,
            "extended": extended,
            "size": size,
            "offset": (page - 1) * size,
        },
    ).all()
    if not games:
        return [reply(payload, code, 1, bytes(width - 4) + pack("<i", 1))]
    out = []
    for i, game in enumerate(games):
        last = i + 1 == len(games)
        name = fixed(game.name, 64)
        if extended:
            counts = [
                max(0, min(65535, n))
                for n in (game.player_count, game.min_players, game.max_players)
            ]
            data = pack(
                "<iHHH2x9i64s256xi",
                game.world_id,
                *counts,
                game.game_level,
                game.player_skill_level,
                game.rules_set,
                game.gen_field1,
                game.gen_field2,
                game.gen_field3,
                bool(game.game_password),
                game.status,
                game.game_host_type,
                name,
                last,
            )
        else:
            data = pack(
                "<i64s4i",
                game.world_id,
                name,
                game.status,
                game.game_host_type,
                game.player_count,
                last,
            )
        out.append(reply(payload, code, 0, data))
    return out
