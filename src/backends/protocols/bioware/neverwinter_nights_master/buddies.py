"""Persistent buddy lists and independent, expiring availability flags."""

from sqlalchemy.orm import Session

from core.contracts.neverwinter_nights_master import Command

from . import data as storage
from .limits import setting
from .registry import reap


def _list(db: Session, account: str) -> dict:
    reap(db)
    rows = storage.select_biomaster_buddies(db, {"account": account})
    return dict(
        outcome="ok",
        buddies=[(r.buddy, str(r.ip or ""), r.game_port or 0) for r in rows],
    )


def _update(
    db: Session, account: str, buddy: str, add: bool, cost: int, budget: int
) -> dict:
    params = {"account": account, "buddy": buddy}
    # Lock one list for both the byte-budget check and the mutation.
    storage.select_update(db, params)
    if not add:
        storage.delete_biomaster_buddies(db, params)
        return dict(outcome="ok")
    row = storage.select_biomaster_buddies_update(db, params).one()
    if not row.present:
        if cost <= 0 or row.used + cost > budget:
            return dict(outcome="failed")
        storage.insert_biomaster_buddies(db, dict(params, cost=cost))
    return dict(outcome="ok")


def _set_availability(db: Session, account: str, value: int) -> dict:
    params = {
        "account": account,
        "value": value,
        "max": setting("MAX_AVAILABILITIES", 65536),
        "ttl": setting("AVAILABILITY_TTL_SECS", 300),
    }
    storage.select_set_availability(db)
    storage.delete_biomaster_availability(db)
    changed = storage.insert_biomaster_availability(db, params).scalar()
    return dict(outcome="failed" if changed is None else "ok")


def buddies(db: Session, cmd: Command) -> dict:
    account = cmd.name
    if cmd.action in {"add_buddy", "remove_buddy"}:
        return _update(
            db,
            account,
            cmd.buddy,
            cmd.action == "add_buddy",
            cmd.contact_cost,
            cmd.contact_budget,
        )
    if cmd.action == "set_flag":
        return _set_availability(db, account, cmd.value)
    if cmd.action == "list_buddies":
        return _list(db, account)
    flag = storage.select_biomaster_availability(db, {"account": account}).scalar()
    return dict(outcome="ok", flag=flag or 0)
