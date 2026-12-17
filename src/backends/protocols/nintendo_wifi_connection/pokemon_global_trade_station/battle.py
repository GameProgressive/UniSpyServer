"""Battle Tower / Subway uploads, room positions and leader snapshots."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.protocols.nintendo_wifi_connection import DwcGtsBattle
from backends.protocols.nintendo_wifi_connection.pokemon import plain
from core.contracts.nintendo_wifi_connection.http import NintendoHttpPayload
from core.contracts.nintendo_wifi_connection.pokemon import Query

_ROOM_LIMIT = 4096


def _download(
    db: Session, generation: int, pid: int, rank: int, room: int, size: int
) -> bytes:
    values = {"g": generation, "pid": pid, "rank": rank, "room": room}
    rows = db.scalars(
        sa.select(DwcGtsBattle.body)
        .select_from(DwcGtsBattle)
        .where(
            sa.and_(
                (DwcGtsBattle.generation == sa.bindparam("g")),
                (DwcGtsBattle.rank == sa.bindparam("rank")),
                (DwcGtsBattle.room == sa.bindparam("room")),
                (DwcGtsBattle.pid != sa.bindparam("pid")),
            )
        )
        .order_by(DwcGtsBattle.position)
        .limit(sa.literal(7)),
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
        sa.select(DwcGtsBattle.leader)
        .select_from(DwcGtsBattle)
        .where(
            sa.and_(
                (DwcGtsBattle.generation == sa.bindparam("g")),
                (DwcGtsBattle.rank == sa.bindparam("rank")),
                (DwcGtsBattle.room == sa.bindparam("room")),
                DwcGtsBattle.leader.is_not(None),
            )
        )
        .order_by(DwcGtsBattle.led_at.desc(), DwcGtsBattle.pid)
        .limit(sa.literal(30)),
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
        sa.select(
            sa.func.pg_advisory_xact_lock(sa.literal(1735685250), sa.bindparam("slot"))
        ),
        {"slot": generation * 500 + rank * 50 + room},
    )
    values = {"g": generation, "pid": pid, "rank": rank, "room": room}
    count, old = db.execute(
        sa.select(
            sa.func.count().filter(DwcGtsBattle.pid != sa.bindparam("pid")),
            sa.func.max(DwcGtsBattle.position).filter(
                DwcGtsBattle.pid == sa.bindparam("pid")
            ),
        )
        .select_from(DwcGtsBattle)
        .where(
            sa.and_(
                (DwcGtsBattle.generation == sa.bindparam("g")),
                (DwcGtsBattle.rank == sa.bindparam("rank")),
                (DwcGtsBattle.room == sa.bindparam("room")),
            )
        ),
        values,
    ).one()
    if count >= _ROOM_LIMIT:
        return False
    position = min(7 - wins, count)
    previous = count if old is None else old
    if position != previous:
        db.execute(
            sa.update(DwcGtsBattle)
            .values({"position": (DwcGtsBattle.position + sa.bindparam("p_shift"))})
            .where(
                sa.and_(
                    (DwcGtsBattle.generation == sa.bindparam("p_g")),
                    (DwcGtsBattle.rank == sa.bindparam("p_rank")),
                    (DwcGtsBattle.room == sa.bindparam("p_room")),
                    (DwcGtsBattle.pid != sa.bindparam("p_pid")),
                    DwcGtsBattle.position.between(
                        sa.bindparam("p_low"), sa.bindparam("p_high")
                    ),
                )
            )
            .execution_options(synchronize_session=False),
            {
                f"p_{k}": v
                for k, v in dict(
                    values,
                    low=min(previous, position),
                    high=max(previous, position),
                    shift=1 if position < previous else -1,
                ).items()
            },
        )
    # Preserve a leader's last seven-win profile across later lower scores.
    offset = 0xA8 if generation == 4 else 0xB4
    leader = record[offset : offset + 34] if wins == 7 else None
    incoming = pg.insert(DwcGtsBattle).values(
        {
            "generation": sa.bindparam("g"),
            "pid": sa.bindparam("pid"),
            "rank": sa.bindparam("rank"),
            "room": sa.bindparam("room"),
            "wins": sa.bindparam("wins"),
            "position": sa.bindparam("position"),
            "body": sa.bindparam("body"),
            "leader": sa.bindparam("leader"),
            "led_at": sa.case(
                ((sa.bindparam("wins") == sa.literal(7)), sa.func.clock_timestamp())
            ),
        }
    )
    db.execute(
        incoming.on_conflict_do_update(
            index_elements=["generation", "rank", "room", "pid"],
            set_={
                "wins": incoming.excluded.wins,
                "position": incoming.excluded.position,
                "body": incoming.excluded.body,
                "leader": sa.func.coalesce(
                    incoming.excluded.leader, DwcGtsBattle.leader
                ),
                "led_at": sa.func.coalesce(
                    incoming.excluded.led_at, DwcGtsBattle.led_at
                ),
            },
        ).execution_options(dml_strategy="orm"),
        dict(values, wins=wins, position=position, body=record, leader=leader),
    )
    return True


def handle(
    db: Session, generation: int, pid: int, action: str, data: Query
) -> bytes | NintendoHttpPayload:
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
