"""The one-time GameStats query wrapper shared by Pokémon GTS and Plaza."""

import hmac
import base64
import re
import time

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

import core.contracts.nintendo_wifi_connection.pokemon_global_trade_station_requests as fnt_gts
import core.contracts.nintendo_wifi_connection.pokemon_plaza_requests as fnt_plaza
from backends.library.database.protocols.nintendo_wifi_connection import (
    DwcPkmnWrapperTokens,
)
from core.contracts.nintendo_wifi_connection.http import NintendoHttpPayload

_MAX_TOKENS = 16384


def plain(body: str, status: int = 200) -> NintendoHttpPayload:
    return NintendoHttpPayload(
        body=body.encode(),
        status=status,
        headers={"Content-Type": "text/plain; charset=utf-8"},
    )


def _error(reason: str) -> NintendoHttpPayload:
    # Clients expect these fields padded to exactly 22 bytes.
    return plain(f"error: {reason:<15}")


def _challenge(
    db: Session, path: str, pid: int, ttl: int, expected: str
) -> NintendoHttpPayload:
    # Serialize admission only. Atomic DELETE ... RETURNING consumes challenges
    # without blocking unrelated requests, even with multiple backend workers.
    db.execute(
        sa.select(sa.func.pg_advisory_xact_lock(sa.literal(1735685249), sa.literal(1)))
    )
    now = int(time.time())
    if ttl <= 0 or ttl > 2**63 - 1 - now:
        return plain("invalid challenge lifetime", 503)
    db.execute(
        sa.delete(DwcPkmnWrapperTokens)
        .where(DwcPkmnWrapperTokens.expires_at <= sa.bindparam("now"))
        .execution_options(synchronize_session=False),
        {"now": now},
    )
    if not re.fullmatch("[0-9a-f]{40}", expected):
        return plain("invalid challenge", 400)
    # Store the 20-byte expected response in the legacy varchar(32) column.
    token = base64.b64encode(bytes.fromhex(expected)).decode()
    incoming = pg.insert(DwcPkmnWrapperTokens).from_select(
        ["path", "pid", "token", "expires_at"],
        sa.select(
            sa.bindparam("path", type_=sa.Text),
            sa.bindparam("pid"),
            sa.bindparam("token"),
            sa.bindparam("expires"),
        ).where(
            sa.select(sa.func.count())
            .select_from(DwcPkmnWrapperTokens)
            .where(
                sa.or_(
                    (DwcPkmnWrapperTokens.path != sa.bindparam("path", type_=sa.Text)),
                    (DwcPkmnWrapperTokens.pid != sa.bindparam("pid")),
                )
            )
            .scalar_subquery()
            < sa.bindparam("capacity")
        ),
        include_defaults=False,
    )
    saved = db.scalar(
        incoming.on_conflict_do_update(
            index_elements=["path", "pid"],
            set_={
                "token": incoming.excluded.token,
                "expires_at": incoming.excluded.expires_at,
            },
        )
        .returning(DwcPkmnWrapperTokens.token)
        .execution_options(dml_strategy="orm"),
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
    return plain("")


def resolve(
    db: Session,
    request: fnt_gts.PokemonGTSRequest | fnt_plaza.PokemonPlazaRequest,
    ttl: int = 300,
) -> NintendoHttpPayload | tuple[int, bytes]:
    """Call only after matching a known route. Never trust a raw body as a PID proof."""
    pid = request.pid
    if request.error == "pid" and request.proof is None:
        return _error("pid")
    if not request.configured:
        return plain("unconfigured title", 503)
    if request.proof is None:
        if request.error:
            return _error("data length")
        return _challenge(db, request.path, pid, ttl, request.expected_proof)
    result = db.execute(
        sa.delete(DwcPkmnWrapperTokens)
        .where(
            sa.and_(
                (DwcPkmnWrapperTokens.path == sa.bindparam("path", type_=sa.Text)),
                (DwcPkmnWrapperTokens.pid == sa.bindparam("pid")),
            )
        )
        .returning(DwcPkmnWrapperTokens.token, DwcPkmnWrapperTokens.expires_at)
        .execution_options(synchronize_session=False),
        {"path": request.path, "pid": pid},
    ).first()
    if result is None:
        return _error("token not found")
    if result.expires_at <= int(time.time()):
        return _error("token expired")
    supplied = request.proof
    if not supplied.isascii() or not hmac.compare_digest(
        supplied.lower(), base64.b64decode(result.token).hex()
    ):
        return _error("incorrect hash")
    if request.payload is None:
        return _error(request.error or "data length")
    return pid, request.payload
