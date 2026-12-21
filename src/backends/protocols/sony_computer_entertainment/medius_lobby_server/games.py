"""App-scoped MLS game discovery, admission and server reports."""

from sqlalchemy.orm import Session

from backends.protocols.sony_computer_entertainment.medius import Channel
from backends.services.account_grants import owns
from core.contracts.sony_computer_entertainment.commands import Application

from . import data as storage


def create(db: Session, channel: Channel, payload: Application) -> dict:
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
        return dict(outcome="invalid_request", id=0)
    if app > 0 and app != channel.app_id:
        return dict(outcome="unavailable", id=0)
    if bool(payload.password) != bool(payload.grant_envelope):
        return dict(outcome="invalid_request", id=0)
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
        "password": payload.password,
        "envelope": payload.grant_envelope,
    }
    # Check all three quotas under one transaction-scoped lock.
    storage.select_create(db)
    world = storage.insert_mls_game_worlds(db, args)
    return dict(outcome="ok" if world else "creation_failed", id=world or 0)


def leave(db: Session, account: int) -> None:
    # Lock the parent before removing membership, as in join() and report().
    storage.select_mls_game_worlds(db, {"account": account})
    old = storage.delete_mls_game_world_players(db, {"account": account})
    if old:
        storage.update_mls_game_worlds(db, {"old": old})


def join(db: Session, channel: Channel, payload: Application) -> dict:
    world = payload.world
    account = channel.account_id
    if account is None:
        return dict(outcome="unavailable")
    args = {"app": channel.app_id, "world": world, "account": account}
    # Lock both worlds in stable order when users swap between full games.
    rows = storage.select_mls_game_worlds_join(db, args)
    game = next((row for row in rows if row.world_id == world), None)
    if not game:
        return dict(outcome="unavailable")
    players = storage.select_mls_game_world_players(db, args).one()
    if not players[1]:
        if game.status != "open":
            return dict(outcome="unavailable")
        if game.game_password:
            if not owns(payload.password, game.game_password):
                return dict(outcome="access_denied")
        if players[0] >= game.max_players:
            return dict(outcome="full")
        leave(db, account)
        storage.insert_mls_game_world_players(db, args)
        storage.update_mls_game_worlds_join(db, {**args, "count": players[0] + 1})
    return dict(
        outcome="ok",
        world=world,
        session=channel.session_key,
        access=channel.access_key,
    )


def report(db: Session, channel: Channel, payload: Application) -> None:
    if payload.malformed or payload.key != channel.session_key:
        return
    world, count = payload.world, payload.count
    status = payload.status
    if count < 0 or status not in ("open", "active", "closed"):
        return
    args = {
        "world": world,
        "app": channel.app_id,
        "account": channel.account_id,
        "count": count,
        "status": status,
    }
    changed = storage.update_mls_game_worlds_report(db, args)
    if changed and status == "closed":
        storage.delete_dme_clients(db, args)
        storage.delete_mls_game_world_players_report(db, args)


def listing(
    db: Session, channel: Channel, payload: Application, extended: bool
) -> dict:
    if extended:
        page, size = 1, 128
    else:
        page, size = payload.page, payload.limit
        if page < 1 or not 1 <= size <= 128:
            return dict(outcome="unavailable", rows=[])
    games = storage.select_mls_game_worlds_listing(
        db,
        {
            "app": channel.app_id,
            "extended": extended,
            "size": size,
            "offset": (page - 1) * size,
        },
    ).all()
    return dict(
        outcome="ok" if games else "empty",
        rows=[
            dict(
                world_id=x.world_id,
                name=x.name,
                status=x.status,
                game_host_type=x.game_host_type,
                player_count=x.player_count,
                min_players=x.min_players,
                max_players=x.max_players,
                game_level=x.game_level,
                player_skill_level=x.player_skill_level,
                rules_set=x.rules_set,
                gen_field1=x.gen_field1,
                gen_field2=x.gen_field2,
                gen_field3=x.gen_field3,
                protected=bool(x.game_password),
            )
            for x in games
        ],
    )
