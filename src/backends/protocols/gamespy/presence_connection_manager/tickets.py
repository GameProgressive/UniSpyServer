"""Short-lived GP login tickets shared by GPSP and PeerChat."""

import hashlib
import hmac
import secrets
from redis import Redis
from core.configs import CONFIG
from core.contracts.presence_connection_manager.proof import (
    generate_proof,
    SERVER_CHALLENGE,
)
from core.contracts.presence_connection_manager.requests import LoginRequest
from core.contracts.presence_connection_manager.results import LoginData

store = Redis.from_url(CONFIG.redis.url, decode_responses=True)


def key(ticket: str) -> str:
    return "unispy:gp:ticket:" + hashlib.sha256(ticket.encode()).hexdigest()


def issue(req: LoginRequest, player: LoginData) -> str | None:
    expected = generate_proof(
        req.user_data,
        req.type,
        req.partner_id,
        req.user_challenge,
        SERVER_CHALLENGE,
        player.password_hash,
    )
    if player.banned_flag or not hmac.compare_digest(expected, req.response.lower()):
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
