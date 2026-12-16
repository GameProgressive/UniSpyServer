"""The one-time GameStats query wrapper shared by Pokémon GTS and Plaza."""

import hmac
import secrets
import time

from sqlalchemy import text
from sqlalchemy.orm import Session

import core.contracts.dwc.gts_requests as fnt_gts
import core.contracts.dwc.plaza_requests as fnt_plaza
from core.contracts.dwc.http import Response
from core.contracts.dwc.pokemon import sign_token

_MAX_TOKENS = 16384


def plain(body: str, status: int = 200) -> Response:
    return Response(
        body=body.encode(),
        status=status,
        headers={"Content-Type": "text/plain; charset=utf-8"},
    )


def _error(reason: str) -> Response:
    # Clients expect these fields padded to exactly 22 bytes.
    return plain(f"error: {reason:<15}")


def _challenge(db: Session, path: str, pid: int, ttl: int) -> Response:
    # Serialize admission only. Atomic DELETE ... RETURNING consumes challenges
    # without blocking unrelated requests, even with multiple backend workers.
    db.execute(text("SELECT pg_advisory_xact_lock(1735685249, 1)"))
    now = int(time.time())
    if ttl <= 0 or ttl > 2**63 - 1 - now:
        return plain("invalid challenge lifetime", 503)
    db.execute(
        text("DELETE FROM dwc.pkmn_wrapper_tokens WHERE expires_at <= :now"),
        {"now": now},
    )
    token = secrets.token_hex(16)
    saved = db.scalar(
        text("""
        INSERT INTO dwc.pkmn_wrapper_tokens (path,pid,token,expires_at)
        SELECT :path,:pid,:token,:expires WHERE (
            SELECT count(*) FROM dwc.pkmn_wrapper_tokens
            WHERE path <> :path OR pid <> :pid
        ) < :capacity
        ON CONFLICT (path,pid) DO UPDATE SET token=excluded.token, expires_at=excluded.expires_at
        RETURNING token
    """),
        {
            "path": path,
            "pid": pid,
            "token": token,
            "expires": now + ttl,
            "capacity": _MAX_TOKENS,
        },
    )
    if saved is None:
        return plain("too many pending challenges", 503)
    return plain(token)


def resolve(
    db: Session,
    request: fnt_gts.PokemonGTSRequest | fnt_plaza.PokemonPlazaRequest,
    key: str,
    ttl: int = 300,
) -> Response | tuple[int, bytes]:
    """Call only after matching a known route. Never trust a raw body as a PID proof."""
    pid = request.command.pid
    if request.command.error == "pid" and request.command.proof is None:
        return _error("pid")
    if not key:
        return plain("unconfigured title", 503)
    if request.command.proof is None:
        if request.command.error:
            return _error("data length")
        return _challenge(db, request.path, pid, ttl)
    result = db.execute(
        text("""
        DELETE FROM dwc.pkmn_wrapper_tokens WHERE path=:path AND pid=:pid
        RETURNING token, expires_at
    """),
        {"path": request.path, "pid": pid},
    ).first()
    if result is None:
        return _error("token not found")
    if result.expires_at <= int(time.time()):
        return _error("token expired")
    supplied = request.command.proof
    if not supplied.isascii() or not hmac.compare_digest(
        supplied.lower(), sign_token(key, result.token)
    ):
        return _error("incorrect hash")
    if request.command.payload is None:
        return _error(request.command.error or "data length")
    return pid, request.command.payload
