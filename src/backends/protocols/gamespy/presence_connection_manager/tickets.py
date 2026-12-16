"""Short-lived GP login tickets shared by GPSP and PeerChat."""

import hashlib
import hmac
import secrets

from sqlalchemy import text

import core.contracts.presence_connection_manager.requests as fnt
from backends.library.database.engine import get_engine
from backends.library.database.expiry import prune
from core.contracts.presence_connection_manager.proof import (
    generate_proof,
)
from core.contracts.presence_connection_manager.results import LoginData


def save(ticket: str, profile_id: int, ttl: int = 3600) -> None:
    with get_engine().begin() as db:
        prune(db, "gamespy.login_tickets")
        db.execute(
            text("""INSERT INTO gamespy.login_tickets(ticket_hash, profile_id, expires_at)
            VALUES (:key, :pid, clock_timestamp()+make_interval(secs => :ttl))"""),
            {"key": key(ticket), "pid": profile_id, "ttl": ttl},
        )


def key(ticket: str) -> str:
    return hashlib.sha256(ticket.encode()).hexdigest()


def verify(req: fnt.LoginRequest, password_hash: str) -> bool:
    expected = generate_proof(
        req.user_data,
        req.type,
        req.partner_id,
        req.user_challenge,
        req.server_challenge,
        password_hash,
    )
    return bool(
        req.user_challenge
        and req.server_challenge
        and req.response.isascii()
        and hmac.compare_digest(expected, req.response.lower())
    )


def issue(req: fnt.LoginRequest, player: LoginData) -> str | None:
    if player.banned_flag or not verify(req, player.password_hash):
        return None
    ticket = secrets.token_urlsafe(16) + "__"
    save(ticket, player.profile_id)
    return ticket


def revoke(ticket: str) -> None:
    with get_engine().begin() as db:
        db.execute(
            text("DELETE FROM gamespy.login_tickets WHERE ticket_hash=:key"),
            {"key": key(ticket)},
        )


def resolve(ticket: str) -> int | None:
    if len(ticket) != 24:
        return None
    with get_engine().connect() as db:
        value = db.scalar(
            text(
                "SELECT profile_id FROM gamespy.login_tickets WHERE ticket_hash=:key AND expires_at>clock_timestamp()"
            ),
            {"key": key(ticket)},
        )
    return int(str(value)) if value else None
