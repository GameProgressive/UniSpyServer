"""App-scoped MLS game discovery, admission and server reports."""

import hashlib
import hmac
import secrets
from struct import pack

from sqlalchemy.orm import Session

from backends.protocols.sony_computer_entertainment.medius import Channel
from core.contracts.sony_computer_entertainment.commands import Application
from core.contracts.sony_computer_entertainment.medius import fixed
from core.contracts.sony_computer_entertainment.medius_lobby_server import (
    net_info,
    reply,
)

from . import data as storage

DENIED = -985
FULL = -948
PASSWORD = -978


def _password(raw: bytes, salt: bytes) -> str:
    return (salt + hashlib.pbkdf2_hmac("sha256", raw, salt, 100000)).hex()


def create(db: Session, channel: Channel, payload: Application) -> bytes:
    app, minimum, maximum, level, name = (
        payload.app,
        payload.minimum,
        payload.maximum,
        payload.level,
        payload.name,
    )
    skill, rules, g1, g2, g3, host, attrs = (
        payload.skill,
        payload.rules,
        payload.g1,
        payload.g2,
        payload.g3,
        payload.host,
        payload.attrs,
    )
    if maximum <= 0 or not name:
        return reply(payload, 0x1E01, -966, bytes(4))
    if app > 0 and app != channel.app_id:
        return reply(payload, 0x1E01, DENIED, bytes(4))
    raw = payload.game_password
    args = {
        "app": channel.app_id,
        "owner": channel.account_id,
        "name": name,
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
    storage.select_create(db)
    world = storage.insert_mls_game_worlds(db, args)
    return reply(payload, 0x1E01, 0 if world else -988, pack("<i", world or 0))


def leave(db: Session, account: int) -> None:
    # Lock the parent before removing membership, as in join() and report().
    storage.select_mls_game_worlds(db, {"account": account})
    old = storage.delete_mls_game_world_players(db, {"account": account})
    if old:
        storage.update_mls_game_worlds(db, {"old": old})


def join(db: Session, channel: Channel, payload: Application) -> bytes:
    world = payload.world
    account = channel.account_id
    if account is None:
        return reply(payload, 0x2401, DENIED, bytes(160))
    args = {"app": channel.app_id, "world": world, "account": account}
    # Lock both worlds in stable order when users swap between full games.
    rows = storage.select_mls_game_worlds_join(db, args)
    game = next((row for row in rows if row.world_id == world), None)
    if not game:
        return reply(payload, 0x2401, DENIED, bytes(160))
    players = storage.select_mls_game_world_players(db, args).one()
    if not players[1]:
        if game.status != 1:
            return reply(payload, 0x2401, DENIED, bytes(160))
        if game.game_password:
            salt = bytes.fromhex(game.game_password[:32])
            if not hmac.compare_digest(
                game.game_password, _password(payload.game_password, salt)
            ):
                return reply(payload, 0x2401, PASSWORD, bytes(160))
        if players[0] >= game.max_players:
            return reply(payload, 0x2401, FULL, bytes(160))
        leave(db, account)
        storage.insert_mls_game_world_players(db, args)
        storage.update_mls_game_worlds_join(db, {**args, "count": players[0] + 1})
    info = net_info("MLS", world, channel.session_key, channel.access_key, game=True)
    return reply(payload, 0x2401, 0, pack("<i", 4) + info)


def report(db: Session, channel: Channel, payload: Application) -> None:
    if payload.size < 386 or payload.key != channel.session_key:
        return
    world, count = payload.world, payload.count
    status = payload.status
    if count < 0 or status not in (1, 2, 3):
        return
    args = {
        "world": world,
        "app": channel.app_id,
        "account": channel.account_id,
        "count": count,
        "status": status,
    }
    changed = storage.update_mls_game_worlds_report(db, args)
    if changed and status == 3:
        storage.delete_dme_clients(db, args)
        storage.delete_mls_game_world_players_report(db, args)


def listing(
    db: Session, channel: Channel, payload: Application, extended: bool
) -> list[bytes]:
    if extended:
        code, width = 0xEB01, 372
        page, size = 1, 128
    else:
        code, width = 0x2A01, 84
        page, size = payload.page, payload.limit
        if page < 1 or not 1 <= size <= 128:
            return [reply(payload, code, DENIED, bytes(width - 4) + pack("<i", 1))]
    games = storage.select_mls_game_worlds_listing(
        db,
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
