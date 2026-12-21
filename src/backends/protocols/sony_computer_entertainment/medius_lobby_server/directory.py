"""Lobby metadata and the Medius player and clan commands."""

from sqlalchemy.orm import Session

from backends.protocols.sony_computer_entertainment.medius import Channel
from core.contracts.sony_computer_entertainment.commands import Application
from core.settings import runtime_options

from . import data as storage


def clan(db: Session, channel: Channel, operation: str, payload: Application) -> dict:
    args = {"app": channel.app_id, "account": channel.account_id}
    if operation == "CreateClan":
        app, name = payload.app, payload.name
        if app not in (0, channel.app_id) or not name:
            return dict(outcome="invalid_request", id=0)
        if storage.select_mls_clans(db, args):
            return dict(outcome="duplicate_name", id=0)
        clan_id = storage.insert_mls_clans(db, {**args, "name": name})
        return dict(outcome="ok" if clan_id else "invalid_request", id=clan_id or 0)

    wanted = payload.target if operation == "GetClan" else None
    row = storage.select_mls_clans_clan(db, args).first()
    if not row or (wanted is not None and row.clan_id != wanted):
        return dict(rows=[])
    return dict(
        rows=[
            dict(
                clan_id=row.clan_id,
                app_id=row.app_id,
                name=row.name,
                leader_accountid=row.leader_accountid,
                username=row.username,
                channel_id=row.channel_id,
            )
        ]
    )


def player(db: Session, channel: Channel, payload: Application) -> dict:
    account = payload.target
    name = storage.select_mas_accounts_query(db, {"account": account})
    return dict(name=name or "", app=channel.app_id)


def version(db: Session, channel: Channel, payload: Application) -> dict:
    version = runtime_options.get(
        "UNISPY_MLS_SERVER_VERSION", "Medius Lobby Server Version 2.10.0009"
    )
    return dict(version=version)


def locations(db: Session, channel: Channel, payload: Application) -> dict:
    location = runtime_options.get("UNISPY_MLS_LOCATION_NAME", "UniSpy")
    return dict(location=location)


def policy(db: Session, channel: Channel, payload: Application) -> bytes | None:
    if payload.malformed:
        return None
    path = runtime_options.get("UNISPY_MLS_POLICY_FILE")
    policy = b""
    if path:
        with open(path, "rb") as file:
            policy = file.read(65536)
    return policy
