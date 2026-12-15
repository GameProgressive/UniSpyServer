"""The one-time GameStats query wrapper shared by Pokémon GTS and Plaza."""

import base64
import binascii
import hashlib
import hmac
import secrets
import time
from urllib.parse import parse_qs

from sqlalchemy import text
from sqlalchemy.orm import Session

from core.contracts.dwc.http import Request, Response

_SEED_MASK = 0x4A3B2C1D
_MAX_TOKENS = 16384


def _transform(seed: int, data: bytes) -> bytes:
    state = seed | (seed << 16)
    output = bytearray(len(data))
    for i, value in enumerate(data):
        state = (69 * state + 4369) & 0x7FFFFFFF
        output[i] = value ^ ((state >> 16) & 255)
    return bytes(output)


def sign_token(key: str, token: str) -> str:
    return hashlib.sha1((key + token).encode()).hexdigest()


def encode_payload(pid: int, body: bytes) -> str:
    data = pid.to_bytes(4, "little") + body
    seed = sum(data) & 0xFFFFFFFF
    header = (seed ^ _SEED_MASK).to_bytes(4, "big")
    return base64.urlsafe_b64encode(header + _transform(seed, data)).decode("ascii")


def decode_payload(pid: int, value: str) -> bytes:
    """Decode strict, padded URL-safe Base64 or raise a protocol error."""
    try:
        raw = base64.b64decode(value, altchars=b"-_", validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("data length") from exc
    if len(raw) < 8 or base64.urlsafe_b64encode(raw).decode("ascii") != value:
        raise ValueError("data length")
    seed = int.from_bytes(raw[:4], "big") ^ _SEED_MASK
    data = _transform(seed, raw[4:])
    if int.from_bytes(data[:4], "little") != pid:
        raise ValueError("pid")
    if (sum(data) & 0xFFFFFFFF) != seed:
        raise ValueError("check sum")
    return data[4:]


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
    db: Session, request: Request, key: str, ttl: int = 300
) -> Response | tuple[int, bytes]:
    """Call only after matching a known route. Never trust a raw body as a PID proof."""
    try:
        params = parse_qs(request.query, keep_blank_values=True, max_num_fields=16)
    except ValueError:
        return plain("invalid query", 400)
    if any(len(params.get(k, ())) > 1 for k in ("pid", "data", "hash")):
        return plain("duplicate parameter", 400)
    if "pid" not in params:
        return _error("pid")
    value = params["pid"][0]
    if (
        len(value) > 10
        or not value.isascii()
        or not value.isdecimal()
        or int(value) > 0xFFFFFFFF
    ):
        return plain("invalid pid", 400)
    pid = int(value)
    if not key:
        return plain("unconfigured title", 503)
    if "hash" not in params and "data" not in params:
        return _challenge(db, request.path, pid, ttl)
    if "hash" not in params or "data" not in params:
        return _error("data length")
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
    supplied = params["hash"][0]
    if not supplied.isascii() or not hmac.compare_digest(
        supplied.lower(), sign_token(key, result.token)
    ):
        return _error("incorrect hash")
    try:
        return pid, decode_payload(pid, params["data"][0])
    except ValueError as exc:
        return _error(str(exc))
