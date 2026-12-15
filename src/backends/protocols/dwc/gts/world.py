from core.contracts.dwc.pokemon import Query

"""World Exchange state machine. Each call runs inside the DWC request transaction."""


from sqlalchemy import text
from sqlalchemy.orm import Session

from backends.protocols.dwc.pokemon import plain
from core.contracts.dwc.http import Response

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
) -> bytes | Response:
    if data.search is None:
        return plain("invalid worldexchange search body", 400)
    species, gender, minimum, maximum, count = data.search
    if not species:
        return plain("invalid gts search species", 400)
    prefix = _OK if generation == 5 else b""
    if count == 0:
        return prefix
    db.execute(
        text("""
        INSERT INTO dwc.gts_profiles (generation,pid,last_search,updated_at)
        VALUES (:g,:pid,:now,:now)
        ON CONFLICT (generation,pid) DO UPDATE SET last_search=:now, updated_at=:now
    """),
        {"g": generation, "pid": pid, "now": now},
    )
    rows = db.scalars(
        text("""
        SELECT body FROM dwc.gts_records
        WHERE generation=:g AND pid<>:pid AND NOT exchanged
          AND get_byte(body,236)+get_byte(body,237)*256=:species
          AND (:gender=3 OR get_byte(body,238)=:gender)
          AND get_byte(body,239) BETWEEN :minimum AND :maximum
          AND (:country=0 OR get_byte(body,:offset)=:country)
          AND (locked_until IS NULL OR locked_until<:now OR locked_by=:pid)
        ORDER BY deposited_at DESC, trade_id DESC LIMIT :limit
    """),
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
    db.execute(
        text("""
        WITH expired AS (
            SELECT generation,pid,exchange FROM dwc.gts_pending
            WHERE created_at<:cutoff ORDER BY created_at LIMIT 512 FOR UPDATE SKIP LOCKED
        )
        DELETE FROM dwc.gts_pending p USING expired e
        WHERE (p.generation,p.pid,p.exchange)=(e.generation,e.pid,e.exchange)
    """),
        {"cutoff": now - _PENDING_SECONDS},
    )
    db.execute(
        text("""
        INSERT INTO dwc.gts_pending (generation,pid,exchange,trade_id,body,created_at)
        VALUES (:g,:pid,:exchange,:trade,:body,:now)
        ON CONFLICT (generation,pid,exchange) DO UPDATE SET
            trade_id=excluded.trade_id, body=excluded.body, created_at=excluded.created_at
    """),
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
) -> bytes | Response:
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
            text("""
            SELECT 1 FROM dwc.gts_records WHERE generation=:g AND pid=:pid
        """),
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
        text("""
        SELECT r.trade_id, r.body FROM dwc.gts_records r
        JOIN dwc.gts_profiles p ON p.generation=r.generation AND p.pid=:pid
        WHERE r.generation=:g AND r.pid=:target AND NOT r.exchanged
          AND r.deposited_at<=p.last_search
          AND (r.locked_until IS NULL OR r.locked_until<:now OR r.locked_by=:pid)
        FOR UPDATE OF r
    """),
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
        text("""
        UPDATE dwc.gts_records SET locked_by=:pid, locked_until=:until
        WHERE trade_id=:trade
    """),
        {"pid": pid, "until": now + _RESERVATION_SECONDS, "trade": target.trade_id},
    )
    _save_pending(db, generation, pid, record, now, target.trade_id)
    return listing


def _finish(
    db: Session, generation: int, pid: int, data: Query, now: int, exchange: bool
) -> bytes | Response:
    if data.size != 8:
        op = "exchange_finish" if exchange else "post_finish"
        return plain(f"invalid worldexchange {op} body", 400)
    # Keep pending rows on a conflict so the client may retry before expiry.
    key = {"g": generation, "pid": pid, "exchange": exchange}
    discard = text(
        "DELETE FROM dwc.gts_pending WHERE generation=:g AND pid=:pid AND exchange=:exchange"
    )
    pending = db.execute(
        text("""
        SELECT body,created_at,trade_id FROM dwc.gts_pending
        WHERE generation=:g AND pid=:pid AND exchange=:exchange FOR UPDATE
    """),
        key,
    ).first()
    if pending is None:
        return _UNAVAILABLE
    if pending.created_at < now - _PENDING_SECONDS:
        db.execute(discard, key)
        return _UNAVAILABLE
    if not exchange:
        inserted = db.scalar(
            text("""
            INSERT INTO dwc.gts_records (generation,pid,body,deposited_at)
            VALUES (:g,:pid,:body,:created)
            ON CONFLICT (generation,pid) DO NOTHING RETURNING trade_id
        """),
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
        text("""
        DELETE FROM dwc.gts_records WHERE generation=:g AND trade_id=:trade
        AND locked_by=:pid AND NOT exchanged RETURNING pid, body, deposited_at
    """),
        {"g": generation, "trade": pending.trade_id, "pid": pid},
    ).first()
    if target is None:
        return _UNAVAILABLE
    original = bytes(target.body)
    traded = records.trade(generation, bytes(pending.body), original, now)
    db.execute(
        text("""
        INSERT INTO dwc.gts_records (generation,pid,body,deposited_at,exchanged)
        VALUES (:g,:pid,:body,:deposited,true)
    """),
        {
            "g": generation,
            "pid": target.pid,
            "body": traded,
            "deposited": target.deposited_at,
        },
    )
    db.execute(
        text("""
        INSERT INTO dwc.gts_history (trade_id,generation,pid,partner_pid,action,body,created_at)
        VALUES (:trade,:g,:owner,:pid,'offered',:original,:now),
               (:trade,:g,:owner,:pid,'received',:traded,:now)
    """),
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
            text("""
            DELETE FROM dwc.gts_records WHERE generation=:g AND pid=:pid AND NOT exchanged
            AND (locked_until IS NULL OR locked_until<:now) RETURNING trade_id
        """),
            values,
        )
        return _OK if removed else _UNAVAILABLE
    if action == "delete":
        removed = db.scalar(
            text("""
            WITH removed AS (
                DELETE FROM dwc.gts_records WHERE generation=:g AND pid=:pid AND exchanged
                RETURNING trade_id,generation,pid,body
            )
            INSERT INTO dwc.gts_history (trade_id,generation,pid,body,action,created_at)
            SELECT trade_id,generation,pid,body,'withdrawn',:now FROM removed RETURNING id
        """),
            values,
        )
        if removed:
            return _OK
        return b"\x03\x00" if generation == 4 else _MISSING
    row = db.execute(
        text("""
        SELECT trade_id,body,exchanged,deposited_at FROM dwc.gts_records
        WHERE generation=:g AND pid=:pid
    """),
        values,
    ).first()
    if row is None:
        return _MISSING
    if action == "get" or row.exchanged:
        return bytes(row.body)
    if fled_after is not None and row.deposited_at + fled_after <= now:
        removed = db.scalar(
            text("""
            DELETE FROM dwc.gts_records WHERE trade_id=:trade AND NOT exchanged
            RETURNING trade_id
        """),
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
) -> bytes | Response:
    # Serialize a player's two-step operations even before any rows exist.
    db.execute(
        text("SELECT pg_advisory_xact_lock(:lock)"),
        {"lock": (0x4754 << 40) | (generation << 32) | pid},
    )
    if action == "search":
        return _search(db, generation, pid, data, now)
    if action in ("post", "exchange"):
        return _offer(db, generation, pid, data, now, action == "exchange")
    if action in ("post_finish", "exchange_finish"):
        return _finish(db, generation, pid, data, now, action == "exchange_finish")
    return _listing(db, generation, pid, action, now, fled_after)
