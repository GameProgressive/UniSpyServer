"""PostgreSQL owns relay lifetimes and serializes membership changes."""

from uuid import UUID

from sqlalchemy import text

import core.contracts.relay_requests as fnt
from core.contracts.relay import address
from core.settings import runtime_options
from backends.library.database.engine import get_engine

from .sessions import plan

# A fresh allocation can replace an expired ID. A renewal can never insert it.
_OPEN = text("""
INSERT INTO common.relay_leases AS room
    (owner_id, session_id, kind, ttl_seconds, capacity, participants, expires_at)
VALUES (:owner, :sid, :kind, :ttl, :capacity, :participants,
        clock_timestamp() + make_interval(secs => :ttl))
ON CONFLICT (owner_id, session_id) DO UPDATE SET
    kind = excluded.kind, ttl_seconds = excluded.ttl_seconds,
    capacity = excluded.capacity, participants = excluded.participants,
    expires_at = excluded.expires_at
WHERE room.expires_at <= clock_timestamp()
RETURNING session_id
""")

# Reclaim abandoned rows in small batches without waiting on active workers.
_PRUNE = text("""
DELETE FROM common.relay_leases WHERE (owner_id, session_id) IN (
    SELECT owner_id, session_id FROM common.relay_leases
    WHERE expires_at <= statement_timestamp()
    ORDER BY expires_at LIMIT 128 FOR UPDATE SKIP LOCKED
)
""")

# Lock overlapping batches in the same order, then check expiry after waiting.
_LOCK = """
WITH locked AS MATERIALIZED (
    SELECT owner_id, session_id FROM common.relay_leases
    WHERE owner_id = :owner AND session_id = ANY(:ids)
    ORDER BY session_id FOR UPDATE
)
"""
_CLOSE = text(
    _LOCK
    + """
DELETE FROM common.relay_leases AS room USING locked
WHERE room.owner_id = locked.owner_id AND room.session_id = locked.session_id
"""
)
_RENEW = text(
    _LOCK
    + """
UPDATE common.relay_leases AS room SET
    expires_at = clock_timestamp() + make_interval(secs => room.ttl_seconds),
    participants = CASE WHEN :member = '' OR :member = ANY(room.participants)
        THEN room.participants ELSE array_append(room.participants, :member) END
FROM locked
WHERE room.owner_id = locked.owner_id AND room.session_id = locked.session_id
    AND room.expires_at > clock_timestamp()
    AND (:member = '' OR (room.kind = 'peerchat' AND
        (:member = ANY(room.participants) OR cardinality(room.participants) < room.capacity)))
RETURNING room.session_id, room.ttl_seconds
"""
)


def execute(owner: UUID, command: fnt.LeaseCommand) -> fnt.LeaseResult:
    result = fnt.LeaseResult()
    ids = command.sessions
    if command.action == "close":
        with get_engine().begin() as db:
            db.execute(_CLOSE, dict(owner=owner, ids=ids))
        return result
    if command.action == "open":
        if len(ids) != 1 or not command.allocation:
            return result
        try:
            request = plan(command.allocation)
            result = fnt.LeaseResult(
                packets_per_second=int(
                    runtime_options.get("UNISPY_URS_SESSION_PACKETS_PER_SEC", "10000")
                ),
                bytes_per_second=int(
                    runtime_options.get(
                        "UNISPY_URS_SESSION_BYTES_PER_SEC", str(10 * 1024**2)
                    )
                ),
            )
        except ValueError:
            return result
        ttl, capacity = request.ttl_secs, request.max_participants
        assert ttl and capacity
        with get_engine().begin() as db:
            opened = db.scalar(
                _OPEN,
                dict(
                    owner=owner,
                    sid=ids[0],
                    ttl=ttl,
                    capacity=capacity,
                    kind=request.kind,
                    participants=request.participants,
                ),
            )
            db.execute(_PRUNE)
        if opened:
            result.durations[ids[0]] = ttl
            result.capacity = capacity
        return result
    member = ""
    if command.action == "join":
        if len(ids) != 1 or not command.participant:
            return result
        try:
            host, port = address(command.participant)
        except ValueError:
            return result
        member = f"{host}:{port}"
    with get_engine().begin() as db:
        rows = db.execute(_RENEW, dict(owner=owner, ids=ids, member=member))
        result.durations = {sid: ttl for sid, ttl in rows}
    return result
