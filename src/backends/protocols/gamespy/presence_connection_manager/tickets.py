"""Short-lived GP login tickets shared by GPSP and PeerChat."""

import hashlib
import hmac
import secrets

from redis import Redis

import core.contracts.presence_connection_manager.requests as fnt
from core.configs import CONFIG
from core.contracts.presence_connection_manager.proof import (
    generate_proof,
)
from core.contracts.presence_connection_manager.results import LoginData

store = Redis.from_url(CONFIG.backend.redis.url, decode_responses=True)


def key(ticket: str) -> str:
    return "unispy:gp:ticket:" + hashlib.sha256(ticket.encode()).hexdigest()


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
    store.setex(key(ticket), 3600, str(player.profile_id))
    return ticket


def revoke(ticket: str) -> None:
    store.delete(key(ticket))


def resolve(ticket: str) -> int | None:
    if len(ticket) != 24:
        return None
    value = store.get(key(ticket))
    return int(str(value)) if value else None
