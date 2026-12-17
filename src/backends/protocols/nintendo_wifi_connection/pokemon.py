"""The one-time GameStats query wrapper shared by Pokémon GTS and Plaza."""

import hmac
import secrets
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
from core.contracts.nintendo_wifi_connection.pokemon import sign_token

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


def _challenge(db: Session, path: str, pid: int, ttl: int) -> NintendoHttpPayload:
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
    token = secrets.token_hex(16)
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
    return plain(token)


def resolve(
    db: Session,
    request: fnt_gts.PokemonGTSRequest | fnt_plaza.PokemonPlazaRequest,
    key: str,
    ttl: int = 300,
) -> NintendoHttpPayload | tuple[int, bytes]:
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
    supplied = request.command.proof
    if not supplied.isascii() or not hmac.compare_digest(
        supplied.lower(), sign_token(key, result.token)
    ):
        return _error("incorrect hash")
    if request.command.payload is None:
        return _error(request.command.error or "data length")
    return pid, request.command.payload
