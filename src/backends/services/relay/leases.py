"""PostgreSQL owns relay lifetimes and serializes membership changes."""

from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session, aliased

import core.contracts.relay_requests as fnt
from backends.library.database.common import RelayLease
from backends.services.relay.policy import plan
from core.contracts.relay import address
from core.settings import runtime_options

# A fresh allocation can replace an expired ID. A renewal can never insert it.
incoming = pg.insert(RelayLease).values(
    {
        "owner_id": sa.bindparam("owner"),
        "session_id": sa.bindparam("sid"),
        "kind": sa.bindparam("kind"),
        "ttl_seconds": sa.bindparam("ttl"),
        "capacity": sa.bindparam("capacity"),
        "participants": sa.bindparam("participants"),
        "expires_at": (
            sa.func.clock_timestamp()
            + sa.func.make_interval(0, 0, 0, 0, 0, 0, sa.bindparam("ttl"))
        ),
    }
)
_OPEN = (
    incoming.on_conflict_do_update(
        index_elements=["owner_id", "session_id"],
        set_={
            "kind": incoming.excluded.kind,
            "ttl_seconds": incoming.excluded.ttl_seconds,
            "capacity": incoming.excluded.capacity,
            "participants": incoming.excluded.participants,
            "expires_at": incoming.excluded.expires_at,
        },
        where=(RelayLease.expires_at <= sa.func.clock_timestamp()),
    )
    .returning(RelayLease.session_id)
    .execution_options(dml_strategy="orm")
)

# Reclaim abandoned rows in small batches without waiting on active workers.
relay_leases_alias = aliased(RelayLease, name="relay_leases")
_PRUNE = (
    sa.delete(RelayLease)
    .where(
        sa.tuple_(RelayLease.owner_id, RelayLease.session_id).in_(
            sa.select(relay_leases_alias.owner_id, relay_leases_alias.session_id)
            .select_from(relay_leases_alias)
            .where(relay_leases_alias.expires_at <= sa.func.statement_timestamp())
            .order_by(relay_leases_alias.expires_at)
            .limit(sa.literal(128))
            .with_for_update(skip_locked=True)
        )
    )
    .execution_options(synchronize_session=False)
)

# Lock overlapping batches in the same order, then check expiry after waiting.
locked_cte = (
    sa.select(RelayLease.owner_id, RelayLease.session_id)
    .select_from(RelayLease)
    .where(
        sa.and_(
            (RelayLease.owner_id == sa.bindparam("owner")),
            (RelayLease.session_id == sa.any_(sa.bindparam("ids"))),
        )
    )
    .order_by(RelayLease.session_id)
    .with_for_update()
    .cte("locked")
    .prefix_with("MATERIALIZED")
)
_CLOSE = (
    sa.delete(RelayLease)
    .where(
        sa.and_(
            (RelayLease.owner_id == locked_cte.c.owner_id),
            (RelayLease.session_id == locked_cte.c.session_id),
        )
    )
    .execution_options(synchronize_session=False)
)
locked_cte = (
    sa.select(RelayLease.owner_id, RelayLease.session_id)
    .select_from(RelayLease)
    .where(
        sa.and_(
            (RelayLease.owner_id == sa.bindparam("owner")),
            (RelayLease.session_id == sa.any_(sa.bindparam("ids"))),
        )
    )
    .order_by(RelayLease.session_id)
    .with_for_update()
    .cte("locked")
    .prefix_with("MATERIALIZED")
)
_RENEW = (
    sa.update(RelayLease)
    .values(
        {
            "expires_at": (
                sa.func.clock_timestamp()
                + sa.func.make_interval(0, 0, 0, 0, 0, 0, RelayLease.ttl_seconds)
            ),
            "participants": sa.case(
                (
                    sa.or_(
                        (sa.bindparam("member") == sa.literal("")),
                        (sa.bindparam("member") == sa.any_(RelayLease.participants)),
                    ),
                    RelayLease.participants,
                ),
                else_=sa.func.array_append(
                    RelayLease.participants, sa.bindparam("member")
                ),
            ),
        }
    )
    .where(
        sa.and_(
            (RelayLease.owner_id == locked_cte.c.owner_id),
            (RelayLease.session_id == locked_cte.c.session_id),
            (RelayLease.expires_at > sa.func.clock_timestamp()),
            sa.or_(
                (sa.bindparam("member") == sa.literal("")),
                sa.and_(
                    RelayLease.kind.in_(("peerchat", "room")),
                    sa.or_(
                        (sa.bindparam("member") == sa.any_(RelayLease.participants)),
                        (
                            sa.func.cardinality(RelayLease.participants)
                            < RelayLease.capacity
                        ),
                    ),
                ),
            ),
        )
    )
    .returning(RelayLease.session_id, RelayLease.ttl_seconds)
    .execution_options(synchronize_session=False)
)


def execute(owner: UUID, command: fnt.LeaseCommand, db: Session) -> fnt.LeaseResult:
    result = fnt.LeaseResult()
    ids = command.sessions
    if command.action == "close":
        db.execute(_CLOSE, {"owner": owner, "ids": ids})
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
        opened = db.scalar(
            _OPEN,
            {
                "owner": owner,
                "sid": ids[0],
                "ttl": ttl,
                "capacity": capacity,
                "kind": request.kind,
                "participants": request.participants,
            },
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
    rows = db.execute(_RENEW, {"owner": owner, "ids": ids, "member": member})
    result.durations = {sid: ttl for sid, ttl in rows}
    return result
