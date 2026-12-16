"""Bound cleanup work per write. Expiry is checked independently on reads."""

from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

_TABLES = {
    "common.broker_events",
    "gamespy.login_tickets",
    "common.partner_request_nonces",
    "gamespy.peerchat_relay_allocations",
}


def prune(db: Connection | Session, table: str) -> None:
    if table not in _TABLES:
        raise ValueError("Unknown temporary table")
    db.execute(
        text(f"""DELETE FROM {table} WHERE ctid IN (
        SELECT ctid FROM {table} WHERE expires_at <= statement_timestamp()
        ORDER BY expires_at LIMIT 128 FOR UPDATE SKIP LOCKED)""")
    )
