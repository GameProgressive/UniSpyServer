"""Short-lived GP login tickets shared by GPSP and PeerChat."""

from backends.services.account_grants import owns
import hashlib
from datetime import timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

import core.contracts.presence_connection_manager.requests as fnt
from backends.library.database.expiry import prune
from backends.library.database.protocols.gamespy import GamespyLoginTickets
from core.contracts.presence_connection_manager.results import LoginData


def save(ticket: str, profile_id: int, session: Session, ttl: int = 3600) -> None:
    prune(session, "gamespy.login_tickets")
    session.add(
        GamespyLoginTickets(
            ticket_hash=key(ticket),
            profile_id=profile_id,
            expires_at=func.clock_timestamp() + timedelta(seconds=ttl),
        )
    )
    session.flush()


def key(ticket: str) -> str:
    return hashlib.sha256(ticket.encode()).hexdigest()


def owns_account_grant(req: fnt.LoginRequest, credential: str) -> bool:
    return owns(req.local_candidate, credential)


def issue(req: fnt.LoginRequest, player: LoginData, session: Session) -> str | None:
    if player.banned_flag or not owns_account_grant(req, player.password_hash):
        return None
    ticket = req.issued_token
    if not ticket:
        return None
    save(ticket, player.profile_id, session)
    return ticket


def revoke(ticket: str, session: Session) -> None:
    session.query(GamespyLoginTickets).where(
        GamespyLoginTickets.ticket_hash == key(ticket)
    ).delete(synchronize_session=False)


def resolve(ticket: str, session: Session) -> int | None:
    if len(ticket) != 24:
        return None
    return (
        session.query(GamespyLoginTickets.profile_id)
        .where(
            GamespyLoginTickets.ticket_hash == key(ticket),
            GamespyLoginTickets.expires_at > func.clock_timestamp(),
        )
        .scalar()
    )
