from core.contracts.dwc.pokemon import Query

"""Battle Tower / Subway uploads, room positions and leader snapshots."""

from sqlalchemy import text
from sqlalchemy.orm import Session

from backends.protocols.dwc.pokemon import plain
from core.contracts.dwc.http import Response

_ROOM_LIMIT = 4096


def _download(
    db: Session, generation: int, pid: int, rank: int, room: int, size: int
) -> bytes:
    values = {"g": generation, "pid": pid, "rank": rank, "room": room}
    rows = db.scalars(
        text("""
        SELECT body FROM dwc.gts_battle WHERE generation=:g AND rank=:rank
        AND room=:room AND pid<>:pid ORDER BY position LIMIT 7
    """),
        values,
    )
    opponents = [bytes(row) for row in rows]
    opponents.reverse()
    if opponents:
        # A partially populated room repeats the weakest opponents before
        # the ranked sequence. The final opponent is always the strongest.
        padding = [opponents[i % len(opponents)] for i in range(7 - len(opponents))]
        records = b"".join(padding + opponents)
    else:
        records = bytes(7 * size)
    leaders = db.scalars(
        text("""
        SELECT leader FROM dwc.gts_battle WHERE generation=:g AND rank=:rank
        AND room=:room AND leader IS NOT NULL ORDER BY led_at DESC,pid LIMIT 30
    """),
        values,
    )
    return records + b"".join(bytes(profile) for profile in leaders).ljust(
        30 * 34, b"\x00"
    )


def _upload(
    db: Session,
    generation: int,
    pid: int,
    rank: int,
    room: int,
    wins: int,
    record: bytes,
) -> bool:
    # Lock by room, including first admission to a currently empty room.
    db.execute(
        text("SELECT pg_advisory_xact_lock(1735685250, :slot)"),
        {"slot": generation * 500 + rank * 50 + room},
    )
    values = {"g": generation, "pid": pid, "rank": rank, "room": room}
    count, old = db.execute(
        text("""
        SELECT count(*) FILTER (WHERE pid<>:pid), max(position) FILTER (WHERE pid=:pid)
        FROM dwc.gts_battle WHERE generation=:g AND rank=:rank AND room=:room
    """),
        values,
    ).one()
    if count >= _ROOM_LIMIT:
        return False
    position = min(7 - wins, count)
    previous = count if old is None else old
    if position != previous:
        db.execute(
            text("""
            UPDATE dwc.gts_battle SET position=position+:shift
            WHERE generation=:g AND rank=:rank AND room=:room AND pid<>:pid
            AND position BETWEEN :low AND :high
        """),
            dict(
                values,
                low=min(previous, position),
                high=max(previous, position),
                shift=1 if position < previous else -1,
            ),
        )
    # Preserve a leader's last seven-win profile across later lower scores.
    offset = 0xA8 if generation == 4 else 0xB4
    leader = record[offset : offset + 34] if wins == 7 else None
    db.execute(
        text("""
        INSERT INTO dwc.gts_battle AS current
            (generation,pid,rank,room,wins,position,body,leader,led_at)
        VALUES (:g,:pid,:rank,:room,:wins,:position,:body,:leader,
                CASE WHEN :wins=7 THEN clock_timestamp() END)
        ON CONFLICT (generation,rank,room,pid) DO UPDATE SET
            wins=excluded.wins, position=excluded.position, body=excluded.body,
            leader=COALESCE(excluded.leader,current.leader),
            led_at=COALESCE(excluded.led_at,current.led_at)
    """),
        dict(values, wins=wins, position=position, body=record, leader=leader),
    )
    return True


def handle(
    db: Session, generation: int, pid: int, action: str, data: Query
) -> bytes | Response:
    if action == "roomnum":
        return b"\x32\x00"
    size, upload_len = (228, 239) if generation == 4 else (240, 388)
    if action == "download":
        if data.size != 2 or data.rank > 9 or data.room > 49:
            return plain("invalid battle tower/subway download body", 400)
        return _download(db, generation, pid, data.rank, data.room, size)
    if data.size != upload_len:
        return plain("invalid battle tower/subway upload body", 400)
    rank, room, wins = data.rank, data.room, data.wins
    if rank > 9 or room > 49 or wins > 7:
        return plain("invalid battle tower/subway upload body", 400)
    if wins and not _upload(db, generation, pid, rank, room, wins, data.payload or b""):
        return plain("battle facility room full", 503)
    return b"\x01\x00"
