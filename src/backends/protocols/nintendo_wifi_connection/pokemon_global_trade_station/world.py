"""World Exchange state machine. Each call runs inside the DWC request transaction."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.protocols.nintendo_wifi_connection import (
    DwcGtsHistory,
    DwcGtsPending,
    DwcGtsProfiles,
    DwcGtsRecords,
)
from backends.protocols.nintendo_wifi_connection.pokemon import plain
from core.contracts.nintendo_wifi_connection.http import NintendoHttpPayload
from core.contracts.nintendo_wifi_connection.pokemon import Query

from . import records
from .records import Criteria

_OK = b"\x01\x00"
_UNAVAILABLE = b"\x02\x00"
_MISSING = b"\x05\x00"
_INVALID = b"\x0c\x00"
_ERROR = b"\x0e\x00"
_PENDING_SECONDS = 300
_RESERVATION_SECONDS = 30


def _search(
    db: Session, generation: int, pid: int, data: Query, now: int
) -> bytes | NintendoHttpPayload:
    if data.search is None:
        return plain("invalid worldexchange search body", 400)
    species, gender, minimum, maximum, count = data.search
    if not species:
        return plain("invalid gts search species", 400)
    prefix = _OK if generation == 5 else b""
    if count == 0:
        return prefix
    incoming = pg.insert(DwcGtsProfiles).values(
        {
            "generation": sa.bindparam("g"),
            "pid": sa.bindparam("pid"),
            "last_search": sa.bindparam("now"),
            "updated_at": sa.bindparam("now"),
        }
    )
    db.execute(
        incoming.on_conflict_do_update(
            index_elements=["generation", "pid"],
            set_={
                "last_search": sa.bindparam("now"),
                "updated_at": sa.bindparam("now"),
            },
        ).execution_options(dml_strategy="orm"),
        {"g": generation, "pid": pid, "now": now},
    )
    rows = db.scalars(
        sa.select(DwcGtsRecords.body)
        .select_from(DwcGtsRecords)
        .where(
            sa.and_(
                (DwcGtsRecords.generation == sa.bindparam("g")),
                (DwcGtsRecords.pid != sa.bindparam("pid")),
                sa.not_(DwcGtsRecords.exchanged),
                (
                    (
                        sa.func.get_byte(DwcGtsRecords.body, sa.literal(236))
                        + (
                            sa.func.get_byte(DwcGtsRecords.body, sa.literal(237))
                            * sa.literal(256)
                        )
                    )
                    == sa.bindparam("species")
                ),
                sa.or_(
                    (sa.bindparam("gender") == sa.literal(3)),
                    (
                        sa.func.get_byte(DwcGtsRecords.body, sa.literal(238))
                        == sa.bindparam("gender")
                    ),
                ),
                sa.func.get_byte(DwcGtsRecords.body, sa.literal(239)).between(
                    sa.bindparam("minimum"), sa.bindparam("maximum")
                ),
                sa.or_(
                    (sa.bindparam("country") == sa.literal(0)),
                    (
                        sa.func.get_byte(DwcGtsRecords.body, sa.bindparam("offset"))
                        == sa.bindparam("country")
                    ),
                ),
                sa.or_(
                    DwcGtsRecords.locked_until.is_(None),
                    (DwcGtsRecords.locked_until < sa.bindparam("now")),
                    (DwcGtsRecords.locked_by == sa.bindparam("pid")),
                ),
            )
        )
        .order_by(DwcGtsRecords.deposited_at.desc(), DwcGtsRecords.trade_id.desc())
        .limit(sa.bindparam("limit")),
        {
            "g": generation,
            "pid": pid,
            "now": now,
            "species": species,
            "gender": gender,
            "minimum": minimum,
            "maximum": maximum or 255,
            "country": data.country,
            "offset": 0x11E if generation == 4 else 0x120,
            "limit": min(count, 7),
        },
    )
    return prefix + b"".join(bytes(row) for row in rows)


def _save_pending(
    db: Session,
    generation: int,
    pid: int,
    record: bytes,
    now: int,
    trade_id: int | None = None,
) -> None:
    expired_cte = (
        sa.select(DwcGtsPending.generation, DwcGtsPending.pid, DwcGtsPending.exchange)
        .select_from(DwcGtsPending)
        .where(DwcGtsPending.created_at < sa.bindparam("cutoff"))
        .order_by(DwcGtsPending.created_at)
        .limit(sa.literal(512))
        .with_for_update(skip_locked=True)
        .cte("expired")
    )
    e = expired_cte.alias("e")
    db.execute(
        sa.delete(DwcGtsPending)
        .where(
            sa.tuple_(
                DwcGtsPending.generation, DwcGtsPending.pid, DwcGtsPending.exchange
            )
            == sa.tuple_(e.c.generation, e.c.pid, e.c.exchange)
        )
        .execution_options(synchronize_session=False),
        {"cutoff": now - _PENDING_SECONDS},
    )
    incoming = pg.insert(DwcGtsPending).values(
        {
            "generation": sa.bindparam("g"),
            "pid": sa.bindparam("pid"),
            "exchange": sa.bindparam("exchange"),
            "trade_id": sa.bindparam("trade"),
            "body": sa.bindparam("body"),
            "created_at": sa.bindparam("now"),
        }
    )
    db.execute(
        incoming.on_conflict_do_update(
            index_elements=["generation", "pid", "exchange"],
            set_={
                "trade_id": incoming.excluded.trade_id,
                "body": incoming.excluded.body,
                "created_at": incoming.excluded.created_at,
            },
        ).execution_options(dml_strategy="orm"),
        {
            "g": generation,
            "pid": pid,
            "exchange": trade_id is not None,
            "trade": trade_id,
            "body": record,
            "now": now,
        },
    )


def _offer(
    db: Session, generation: int, pid: int, data: Query, now: int, exchange: bool
) -> bytes | NintendoHttpPayload:
    size = 292 if generation == 4 else 296
    expected = (296 if exchange else 292) if generation == 4 else 432
    if (
        data.size != expected
        or data.criteria is None
        or data.payload is None
        or len(data.payload) != size
    ):
        action = "exchange" if exchange else "post"
        return plain(f"invalid worldexchange {action} body", 400)
    record = data.payload
    offered = Criteria(*data.criteria)
    if not exchange:
        if db.scalar(
            sa.select(sa.literal(1))
            .select_from(DwcGtsRecords)
            .where(
                sa.and_(
                    (DwcGtsRecords.generation == sa.bindparam("g")),
                    (DwcGtsRecords.pid == sa.bindparam("pid")),
                )
            ),
            {"g": generation, "pid": pid},
        ):
            return _ERROR
        if not offered.valid():
            return _INVALID
        _save_pending(
            db, generation, pid, records.deposit(generation, record, pid, now), now
        )
        return _OK

    target_pid = data.target
    if target_pid == pid:
        return _UNAVAILABLE
    # Recheck the listing after waiting for other buyers. Rows created after
    # this player's last search are ineligible, even when the PID matches.
    target = db.execute(
        sa.select(DwcGtsRecords.trade_id, DwcGtsRecords.body)
        .select_from(
            sa.join(
                DwcGtsRecords,
                DwcGtsProfiles,
                sa.and_(
                    (DwcGtsProfiles.generation == DwcGtsRecords.generation),
                    (DwcGtsProfiles.pid == sa.bindparam("pid")),
                ),
            )
        )
        .where(
            sa.and_(
                (DwcGtsRecords.generation == sa.bindparam("g")),
                (DwcGtsRecords.pid == sa.bindparam("target")),
                sa.not_(DwcGtsRecords.exchanged),
                (DwcGtsRecords.deposited_at <= DwcGtsProfiles.last_search),
                sa.or_(
                    DwcGtsRecords.locked_until.is_(None),
                    (DwcGtsRecords.locked_until < sa.bindparam("now")),
                    (DwcGtsRecords.locked_by == sa.bindparam("pid")),
                ),
            )
        )
        .with_for_update(of=[DwcGtsRecords]),
        {"g": generation, "pid": pid, "target": target_pid, "now": now},
    ).first()
    if target is None:
        return _UNAVAILABLE
    listing = bytes(target.body)
    desired = Criteria.from_record(listing)
    if (
        record[records.exchange_flag(generation)]
        or not offered.valid()
        or not offered.accepts(desired)
        or not desired.accepts(offered)
    ):
        return _INVALID
    db.execute(
        sa.update(DwcGtsRecords)
        .values(
            {
                "locked_by": sa.bindparam("p_pid"),
                "locked_until": sa.bindparam("p_until"),
            }
        )
        .where(DwcGtsRecords.trade_id == sa.bindparam("p_trade"))
        .execution_options(synchronize_session=False),
        {
            f"p_{k}": v
            for k, v in {
                "pid": pid,
                "until": now + _RESERVATION_SECONDS,
                "trade": target.trade_id,
            }.items()
        },
    )
    _save_pending(db, generation, pid, record, now, target.trade_id)
    return listing


def _finish(
    db: Session, generation: int, pid: int, data: Query, now: int, exchange: bool
) -> bytes | NintendoHttpPayload:
    if data.size != 8:
        op = "exchange_finish" if exchange else "post_finish"
        return plain(f"invalid worldexchange {op} body", 400)
    # Keep pending rows on a conflict so the client may retry before expiry.
    key = {"g": generation, "pid": pid, "exchange": exchange}
    discard = (
        sa.delete(DwcGtsPending)
        .where(
            sa.and_(
                (DwcGtsPending.generation == sa.bindparam("g")),
                (DwcGtsPending.pid == sa.bindparam("pid")),
                (DwcGtsPending.exchange == sa.bindparam("exchange")),
            )
        )
        .execution_options(synchronize_session=False)
    )
    pending = db.execute(
        sa.select(DwcGtsPending.body, DwcGtsPending.created_at, DwcGtsPending.trade_id)
        .select_from(DwcGtsPending)
        .where(
            sa.and_(
                (DwcGtsPending.generation == sa.bindparam("g")),
                (DwcGtsPending.pid == sa.bindparam("pid")),
                (DwcGtsPending.exchange == sa.bindparam("exchange")),
            )
        )
        .with_for_update(),
        key,
    ).first()
    if pending is None:
        return _UNAVAILABLE
    if pending.created_at < now - _PENDING_SECONDS:
        db.execute(discard, key)
        return _UNAVAILABLE
    if not exchange:
        inserted = db.scalar(
            pg.insert(DwcGtsRecords)
            .values(
                {
                    "generation": sa.bindparam("g"),
                    "pid": sa.bindparam("pid"),
                    "body": sa.bindparam("body"),
                    "deposited_at": sa.bindparam("created"),
                }
            )
            .on_conflict_do_nothing(index_elements=["generation", "pid"])
            .returning(DwcGtsRecords.trade_id)
            .execution_options(dml_strategy="orm"),
            {
                "g": generation,
                "pid": pid,
                "body": bytes(pending.body),
                "created": pending.created_at,
            },
        )
        if inserted is None:
            return _MISSING if generation == 4 else _UNAVAILABLE
        db.execute(discard, key)
        return _OK

    # A buyer may finish after the reservation window provided nobody
    # superseded it. DELETE atomically checks ownership and consumes the listing.
    target = db.execute(
        sa.delete(DwcGtsRecords)
        .where(
            sa.and_(
                (DwcGtsRecords.generation == sa.bindparam("g")),
                (DwcGtsRecords.trade_id == sa.bindparam("trade")),
                (DwcGtsRecords.locked_by == sa.bindparam("pid")),
                sa.not_(DwcGtsRecords.exchanged),
            )
        )
        .returning(DwcGtsRecords.pid, DwcGtsRecords.body, DwcGtsRecords.deposited_at)
        .execution_options(synchronize_session=False),
        {"g": generation, "trade": pending.trade_id, "pid": pid},
    ).first()
    if target is None:
        return _UNAVAILABLE
    original = bytes(target.body)
    traded = records.trade(generation, bytes(pending.body), original, now)
    db.execute(
        pg.insert(DwcGtsRecords)
        .values(
            {
                "generation": sa.bindparam("g"),
                "pid": sa.bindparam("pid"),
                "body": sa.bindparam("body"),
                "deposited_at": sa.bindparam("deposited"),
                "exchanged": sa.true(),
            }
        )
        .execution_options(dml_strategy="orm"),
        {
            "g": generation,
            "pid": target.pid,
            "body": traded,
            "deposited": target.deposited_at,
        },
    )
    db.execute(
        pg.insert(DwcGtsHistory)
        .values(
            [
                {
                    "trade_id": sa.bindparam("trade"),
                    "generation": sa.bindparam("g"),
                    "pid": sa.bindparam("owner"),
                    "partner_pid": sa.bindparam("pid"),
                    "action": sa.literal("offered"),
                    "body": sa.bindparam("original"),
                    "created_at": sa.bindparam("now"),
                },
                {
                    "trade_id": sa.bindparam("trade"),
                    "generation": sa.bindparam("g"),
                    "pid": sa.bindparam("owner"),
                    "partner_pid": sa.bindparam("pid"),
                    "action": sa.literal("received"),
                    "body": sa.bindparam("traded"),
                    "created_at": sa.bindparam("now"),
                },
            ]
        )
        .execution_options(dml_strategy="orm"),
        {
            "trade": pending.trade_id,
            "g": generation,
            "owner": target.pid,
            "pid": pid,
            "original": original,
            "traded": traded,
            "now": now,
        },
    )
    db.execute(discard, key)
    return _OK


def _listing(
    db: Session,
    generation: int,
    pid: int,
    action: str,
    now: int,
    fled_after: int | None,
) -> bytes:
    values = {"g": generation, "pid": pid, "now": now}
    if action == "return":
        removed = db.scalar(
            sa.delete(DwcGtsRecords)
            .where(
                sa.and_(
                    (DwcGtsRecords.generation == sa.bindparam("g")),
                    (DwcGtsRecords.pid == sa.bindparam("pid")),
                    sa.not_(DwcGtsRecords.exchanged),
                    sa.or_(
                        DwcGtsRecords.locked_until.is_(None),
                        (DwcGtsRecords.locked_until < sa.bindparam("now")),
                    ),
                )
            )
            .returning(DwcGtsRecords.trade_id)
            .execution_options(synchronize_session=False),
            values,
        )
        return _OK if removed else _UNAVAILABLE
    if action == "delete":
        removed_cte = (
            sa.delete(DwcGtsRecords)
            .where(
                sa.and_(
                    (DwcGtsRecords.generation == sa.bindparam("g")),
                    (DwcGtsRecords.pid == sa.bindparam("pid")),
                    DwcGtsRecords.exchanged,
                )
            )
            .returning(
                DwcGtsRecords.trade_id,
                DwcGtsRecords.generation,
                DwcGtsRecords.pid,
                DwcGtsRecords.body,
            )
            .execution_options(synchronize_session=False)
            .cte("removed")
        )
        removed = db.scalar(
            pg.insert(DwcGtsHistory)
            .from_select(
                ["trade_id", "generation", "pid", "body", "action", "created_at"],
                sa.select(
                    removed_cte.c.trade_id,
                    removed_cte.c.generation,
                    removed_cte.c.pid,
                    removed_cte.c.body,
                    sa.literal("withdrawn"),
                    sa.bindparam("now"),
                ).select_from(removed_cte),
                include_defaults=False,
            )
            .returning(DwcGtsHistory.id)
            .execution_options(dml_strategy="orm"),
            values,
        )
        if removed:
            return _OK
        return b"\x03\x00" if generation == 4 else _MISSING
    row = db.execute(
        sa.select(
            DwcGtsRecords.trade_id,
            DwcGtsRecords.body,
            DwcGtsRecords.exchanged,
            DwcGtsRecords.deposited_at,
        )
        .select_from(DwcGtsRecords)
        .where(
            sa.and_(
                (DwcGtsRecords.generation == sa.bindparam("g")),
                (DwcGtsRecords.pid == sa.bindparam("pid")),
            )
        ),
        values,
    ).first()
    if row is None:
        return _MISSING
    if action == "get" or row.exchanged:
        return bytes(row.body)
    if fled_after is not None and row.deposited_at + fled_after <= now:
        removed = db.scalar(
            sa.delete(DwcGtsRecords)
            .where(
                sa.and_(
                    (DwcGtsRecords.trade_id == sa.bindparam("trade")),
                    sa.not_(DwcGtsRecords.exchanged),
                )
            )
            .returning(DwcGtsRecords.trade_id)
            .execution_options(synchronize_session=False),
            {"trade": row.trade_id},
        )
        return b"\x03\x00" if removed else _ERROR
    return b"\x04\x00"


def handle(
    db: Session,
    generation: int,
    pid: int,
    action: str,
    data: Query,
    now: int,
    fled_after: int | None,
) -> bytes | NintendoHttpPayload:
    # Serialize a player's two-step operations even before any rows exist.
    db.execute(
        sa.select(sa.func.pg_advisory_xact_lock(sa.bindparam("lock"))),
        {"lock": (0x4754 << 40) | (generation << 32) | pid},
    )
    if action == "search":
        return _search(db, generation, pid, data, now)
    if action in ("post", "exchange"):
        return _offer(db, generation, pid, data, now, action == "exchange")
    if action in ("post_finish", "exchange_finish"):
        return _finish(db, generation, pid, data, now, action == "exchange_finish")
    return _listing(db, generation, pid, action, now, fled_after)
