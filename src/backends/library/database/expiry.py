"""Bound cleanup work per write. Expiry is checked independently on reads."""

import sqlalchemy as sa
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from backends.library.database.protocols.common import (
    CommonBrokerEvents,
    CommonPartnerRequestNonces,
)
from backends.library.database.protocols.gamespy import (
    GamespyLoginTickets,
    GamespyPeerchatRelayAllocations,
)

_TABLES = {
    "common.broker_events": CommonBrokerEvents,
    "common.partner_request_nonces": CommonPartnerRequestNonces,
    "gamespy.login_tickets": GamespyLoginTickets,
    "gamespy.peerchat_relay_allocations": GamespyPeerchatRelayAllocations,
}


def prune(db: Connection | Session, table: str) -> None:
    model = _TABLES.get(table)
    if model is None:
        raise ValueError("Unknown temporary table")
    keys = sa.inspect(model).primary_key
    stale = (
        sa.select(*keys)
        .where(model.expires_at <= sa.func.statement_timestamp())
        .order_by(model.expires_at)
        .limit(128)
        .with_for_update(skip_locked=True)
    )
    db.execute(
        sa.delete(model)
        .where(sa.tuple_(*keys).in_(stale))
        .execution_options(synchronize_session=False)
    )
